"""Bundled Google Fonts that templates use and visitors may choose."""

import json
import re
from hashlib import sha256
from pathlib import Path

from .stylesheet import parse, subject

FOLDER = Path(__file__).parent / "fonts"
CATALOG = {
    f["id"]: f for f in json.loads((FOLDER / "catalog.json").read_text(encoding="utf8"))
}
NAMES = {f["name"]: key for key, f in CATALOG.items()}
BODY = [key for key, f in CATALOG.items() if f["body"]]
ROLES = ("title", "subtitle", "author", "headings", "body")
FILES = {file: key for key, f in CATALOG.items() for file in f["files"]}
MIME = "font/ttf"
FALLBACK = {
    "serif": 'Georgia, "Times New Roman", serif',
    "sans-serif": "Arial, Helvetica, sans-serif",
    "display": "Georgia, serif",
    "script": "Georgia, serif",
}
# A choice reaches these elements even where the design names no font for them.
ELEMENTS = {
    "body": "body, body.publication",
    "headings": "h1, h2, h3, h4, h5, h6, .chapter-title, .chapter-number, .chapter-subtitle, .part-title, .part-number, .section-title, .subheading, .contents-title, p.foreword, p.preface, p.introduction, p.prologue, p.epilogue, p.afterword, p.acknowledgments, p.about-the-author, p.other-books, p.appendix, p.glossary, p.references, p.bibliography, p.index, p.author-note",
    "title": ".book-title, .half-title",
    "subtitle": ".subtitle",
    "author": ".author-name",
}


def chosen(fonts):
    """Drop roles that keep the template's font and refuse unknown choices."""
    picks = {role: key for role, key in (fonts or {}).items() if key}
    for role, key in picks.items():
        if role not in ROLES or key not in (BODY if role == "body" else CATALOG):
            raise ValueError("Unknown font choice")
    return picks


def families(rules):
    """Catalog families that a stylesheet names, in order."""
    stacks = " ".join(re.findall(r"font-family:([^;}]*)", rules))
    return list(
        dict.fromkeys(
            k for n in re.findall(r'"([^"]+)"', stacks) if (k := NAMES.get(n))
        )
    )


def faces(rules):
    """Package path and catalog file of every face a stylesheet needs."""
    return {
        f"fonts/{file}": (key, file)
        for key in families(rules)
        for file in CATALOG[key]["files"]
    }


def declare(rules):
    """Put a rule for each needed face before a stylesheet."""
    return (
        "".join(
            f'@font-face {{\n  font-family: "{CATALOG[key]["name"]}";\n'
            f"  font-style: {'italic' if '-italic' in file else 'normal'};\n"
            f"  font-weight: {700 if '-bold' in file else 400};\n"
            f'  src: url("{path}");\n}}\n\n'
            for path, (key, file) in faces(rules).items()
        )
        + rules
    )


def linked(rules):
    """Rules for a preview, which loads its fonts from BookHiiv itself."""
    return rules.replace('url("fonts/', 'url("/api/fonts/')


def read(key, file):
    data = (FOLDER / key / file).read_bytes()
    if sha256(data).hexdigest() != CATALOG[key]["files"][file]:
        raise ValueError("Missing or modified font")
    return data


def role_of(selector):
    """Which choice decides the font of one selector in a design."""
    names = subject(selector)[1]
    if "::first-letter" in selector:
        return "headings"
    for role, wanted in (
        ("title", {"book-title", "half-title"}),
        ("subtitle", {"subtitle"}),
        ("author", {"author-name"}),
        (
            "body",
            {"quote", "epigraph", "dedication", "publisher", "scene-break"},
        ),
    ):
        if names & wanted:
            return role
    if "::first-line" in selector or selector == "body":
        return "body"
    return "headings"


def restyle(design, fonts):
    """Replace a design's fonts with the visitor's choices.

    Font rules move to the end. Ornaments keep their plain serif in place."""
    picks = chosen(fonts)
    if not picks:
        return design
    stacks = {
        role: f'"{CATALOG[key]["name"]}", {FALLBACK[CATALOG[key]["kind"]]}'
        for role, key in picks.items()
    }
    text = re.sub(r"font-family:\s*(?!serif\s*[;}])[^;}]+;?", "", design)
    for role, selectors in ELEMENTS.items():
        if role in stacks:
            text += f"\n{selectors} {{font-family:{stacks[role]}}}"
    for names, body in parse(design):
        value = dict(body).get("font-family")
        if value and value != "serif":
            for name in names:
                text += f"\n{name} {{font-family:{stacks.get(role_of(name), value)}}}"
    return text
