"""Use optional PDF navigation and tags only to identify existing visible lines."""

from collections import defaultdict

from pypdf.errors import PyPdfError

from ..word_chapters import chapter_line
from ..word_patterns import normalize
from ..word_structure import PART
from .fixed import bookmark_tree

TAGS = {
    "/H1": "chapter-title",
    "/H2": "section-title",
    "/H3": "subheading",
    "/P": "paragraph",
    "/BlockQuote": "quote",
    "/Caption": "caption",
}
MALFORMED = (
    PyPdfError,
    TypeError,
    ValueError,
    KeyError,
    IndexError,
    AttributeError,
    RecursionError,
)


def tagged_items(reader):
    """Map page + marked-content ID to a role. Ignore forms and conflicting IDs."""
    root = reader.root_object.get("/StructTreeRoot")
    if not root:
        return {}
    pages = {p.indirect_reference.idnum: n for n, p in enumerate(reader.pages, 1)}
    items = defaultdict(dict)
    pending = [(root, None, None)]
    seen = set()
    budget = 100_000
    while pending:
        node, page, role = pending.pop()
        budget -= 1
        if budget < 0:
            raise ValueError("Oversized PDF structure tree")
        obj = node.get_object()
        if isinstance(obj, list):
            if len(obj) + len(pending) > budget:
                raise ValueError("Oversized PDF structure tree")
            pending.extend((v, page, role) for v in obj)
            continue
        if isinstance(obj, dict):
            if id(obj) in seen or "/Stm" in obj:
                continue
            seen.add(id(obj))
            if "/Pg" in obj:
                page = pages.get(getattr(obj.get("/Pg"), "idnum", None))
            if "/K" in obj:
                pending.append((obj.get("/K"), page, TAGS.get(obj.get("/S"))))
                continue
            obj = obj.get("/MCID")
        if page and role and isinstance(obj, int) and obj >= 0:
            items[page][obj] = role if obj not in items[page] else None
    return items


def marked_text(page, roles):
    """Only simple text operators. Unknown encodings cannot supply replacement text."""
    stream = page.get_contents()
    if stream is None:
        return
    stack = []
    parts = defaultdict(list)
    for operands, operator in stream.operations:
        if operator in (b"BDC", b"BMC"):
            props = operands[-1] if operands else None
            mcid = props.get("/MCID") if isinstance(props, dict) else None
            stack.append(mcid if mcid is not None else stack[-1] if stack else None)
        elif operator == b"EMC":
            stack.pop()
        elif stack and roles.get(stack[-1]) and operator in (b"Tj", b"TJ", b"'", b'"'):
            values = operands[-1] if operator == b"TJ" else operands[-1:]
            parts[stack[-1]].extend(v for v in values if isinstance(v, str))
    for key, values in parts.items():
        yield roles[key], "".join(values)


def outline_roles(tree):
    """Yield (title, page index, role). Nested levels depend on what holds them."""
    top = [title for title, _, depth in tree if not depth]
    whole = len(top) == 1 and sum(depth == 1 for _, _, depth in tree) >= 2
    part = False
    for title, page, depth in tree:
        if not depth:
            part = whole or bool(PART.fullmatch(title))
            # A single root usually repeats the title of the book.
            yield title, page, None if whole else "chapter-title"
            continue
        level = depth - part
        if not level or level == 1 and chapter_line(title):
            yield title, page, "chapter-title"
        else:
            yield title, page, "section-title" if level == 1 else "subheading"


def annotate(pdf, reading):
    """Match navigation on its destination page only, before discarding margins."""
    outlines = defaultdict(list)
    for title, index, role in outline_roles(bookmark_tree(pdf)):
        if role:
            outlines[index + 1].append((title, role))
    missed, ignored = [], []
    try:
        tags = tagged_items(pdf.reader)
    except MALFORMED:
        tags = {}
        ignored.append(1)
    for n in tags.keys() | outlines.keys():
        if n in reading.front or n in reading.illustrated:
            continue
        visible = defaultdict(list)
        for line in reading.pages[n - 1]:
            if not line.figure and not line.ocr:
                visible[normalize(line.text)].append(line)
        if n in tags:
            try:
                matches = defaultdict(list)
                for role, value in marked_text(pdf.reader.pages[n - 1], tags[n]):
                    matches[normalize(value)].append(role)
                for key, roles in matches.items():
                    if len(roles) == len(visible[key]) == 1:
                        line = visible[key][0]
                        if roles[0] != "chapter-title" or len(line.text) <= 120:
                            line.hint, line.evidence = roles[0], "tag"
            except MALFORMED:
                ignored.append(n)
        for title, role in outlines[n]:
            rows = visible[normalize(title)]
            if len(rows) != 1 or rows[0].hint not in (None, role):
                # A missing nested entry costs a link, never a chapter.
                if role == "chapter-title":
                    missed.append(n)
            else:
                rows[0].hint, rows[0].evidence = role, "bookmark"
    if missed:
        reading.warn(
            "pdf_bookmark",
            min(missed),
            "Some PDF bookmarks didn’t match a unique heading on their page. Check the chapter list.",
        )
    if ignored:
        reading.warn(
            "pdf_tags",
            min(ignored),
            "Some PDF structure tags couldn’t be read. Check the paragraph breaks and chapter list.",
        )
