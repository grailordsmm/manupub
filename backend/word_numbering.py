"""Resolve native list counters without modifying the uploaded package."""

import re

from docx.oxml.ns import qn

ONES = [
    "Zero",
    "One",
    "Two",
    "Three",
    "Four",
    "Five",
    "Six",
    "Seven",
    "Eight",
    "Nine",
    "Ten",
    "Eleven",
    "Twelve",
    "Thirteen",
    "Fourteen",
    "Fifteen",
    "Sixteen",
    "Seventeen",
    "Eighteen",
    "Nineteen",
]
TENS = ["Twenty", "Thirty", "Forty", "Fifty", "Sixty", "Seventy", "Eighty", "Ninety"]


def label(n, fmt):
    if fmt == "cardinalText" and 0 < n < 100:
        if n < 20:
            return ONES[n]
        tens, ones = divmod(n, 10)
        return TENS[tens - 2] + ("-" + ONES[ones].lower() if ones else "")
    if fmt == "decimalZero":
        return f"{n:02d}"
    if n <= 0 or n > 3999:
        return str(n)
    if fmt.endswith("Letter"):
        value = chr(65 + (n - 1) % 26) * ((n - 1) // 26 + 1)
    elif fmt.endswith("Roman"):
        value = ""
        for amount, glyph in zip(
            (1000, 900, 500, 400, 100, 90, 50, 40, 10, 9, 5, 4, 1),
            ("M", "CM", "D", "CD", "C", "XC", "L", "XL", "X", "IX", "V", "IV", "I"),
            strict=True,
        ):
            count, n = divmod(n, amount)
            value += glyph * count
    else:
        return str(n)
    return value.lower() if fmt.startswith("lower") else value


def val(node, name, default):
    if node is None:
        return default
    child = node.find(qn("w:" + name))
    return child.get(qn("w:val"), default) if child is not None else default


class Counters:
    """Count list paragraphs the way Word does.

    Instances of one definition share its counters. An instance with its own
    start value restarts them the first time it is used. The styled argument maps
    a list style to the numbering instance that defines its levels.
    """

    def __init__(self, root, styled=None):
        self.styled = styled or {}
        self.counts = {}
        self.used = set()
        self.specs = {}
        self.instances = {}
        self.bases = {}
        if root is not None:
            for item in root.findall(qn("w:num")):
                self.instances[item.get(qn("w:numId"))] = item
            for item in root.findall(qn("w:abstractNum")):
                self.bases[item.get(qn("w:abstractNumId"))] = item

    def base(self, key):
        """The definition holding the levels, following shared list styles."""
        base = None
        for _ in range(4):
            node = self.instances.get(key)
            base = self.bases.get(val(node, "abstractNumId", None))
            key = self.styled.get(val(base, "numStyleLink", None))
            if key is None:
                break
        return base

    def linked_level(self, key, style):
        """The level Word ties to a paragraph style, which outranks the style."""
        base = self.base(key)
        for level in base.findall(qn("w:lvl")) if base is not None else ():
            if val(level, "pStyle", None) == style:
                return min(8, max(0, int(level.get(qn("w:ilvl"), 0))))
        return None

    def spec(self, key, depth):
        if (key, depth) not in self.specs:
            node = self.instances.get(key)
            base = self.base(key)

            def at(parent, name):
                if parent is not None:
                    return next(
                        (
                            x
                            for x in parent.findall(qn("w:" + name))
                            if x.get(qn("w:ilvl")) == str(depth)
                        ),
                        None,
                    )

            override = at(node, "lvlOverride")
            level = override.find(qn("w:lvl")) if override is not None else None
            if level is None:
                level = at(base, "lvl")
            self.specs[key, depth] = (
                int(val(override, "startOverride", val(level, "start", "1"))),
                val(level, "numFmt", "decimal"),
                val(level, "lvlText", f"%{depth + 1}."),
                int(val(level, "lvlRestart", str(depth))),
                level is not None
                and (legal := level.find(qn("w:isLgl"))) is not None
                and legal.get(qn("w:val"), "1") not in ("0", "false", "off"),
                val(override, "startOverride", None) is not None,
            )
        return self.specs[key, depth]

    def advance(self, key, depth):
        start, _, mask, _, legal, restarts = self.spec(key, depth)
        base = self.base(key)
        shared = key if base is None else base.get(qn("w:abstractNumId"))
        counts = self.counts.setdefault(shared, {})
        if restarts and (key, depth) not in self.used:
            counts.pop(depth, None)
        self.used.add((key, depth))
        for level in list(counts):
            if level > depth and self.spec(key, level)[3] > depth:
                del counts[level]
        counts[depth] = counts.get(depth, start - 1) + 1

        def substitute(m):
            i = int(m[1]) - 1
            initial, fmt, *_ = self.spec(key, i)
            return label(
                counts.get(i, initial), "decimal" if legal and i < depth else fmt
            )

        return counts[depth], re.sub(r"%([1-9])", substitute, mask[:256])
