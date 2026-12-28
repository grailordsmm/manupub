"""Compare a finished EPUB with the uploaded file, without the book model.

The other checks compare the EPUB with Book JSON, so they cannot see text that
extraction already lost. This one reads the original again by a separate route:
raw XML or the binary piece table for Word, and pypdf for PDF. It only reports.
"""

import re
import time
import unicodedata
from collections import Counter
from zipfile import BadZipFile, ZipFile

from lxml import etree as ET
from pypdf import PdfReader
from pypdf.errors import PyPdfError

from .doc_text import paragraphs as doc_paragraphs

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
MC = "{http://schemas.openxmlformats.org/markup-compatibility/2006}"
A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"
R = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}"
VML = "{urn:schemas-microsoft-com:vml}"
EP = "{http://www.idpf.org/2007/ops}"
GONE = {W + "del", W + "moveFrom"}
# Simplifications that leave text out on purpose and already tell the author.
EXPLAIN_TEXT = {
    "changed_field",
    "changed_note",
    "changed_note_object",
    "changed_object",
    "changed_symbol",
}
EXPLAIN_PICTURES = {
    "changed_picture_format",
    "changed_linked_picture",
    "changed_shape",
    "changed_object",
    "changed_note_object",
    "changed_revisions",
}
SECONDS = 20
MESSAGE = (
    "Some text or pictures in your original file could not be found in this eBook. "
    "Compare the eBook with your file before publishing."
)


def key(value):
    """Letters and digits only, so spacing, hyphens and quotes never matter."""
    return "".join(
        c for c in unicodedata.normalize("NFKC", value).casefold() if c.isalnum()
    )


def parse(data):
    return ET.fromstring(
        data, ET.XMLParser(resolve_entities=False, no_network=True, huge_tree=False)
    )


def off(node):
    return node is None or node.get(W + "val", "1") in ("0", "false", "off")


def hidden_styles(data):
    """Style IDs that hide their text, including through a parent style."""
    parents, hidden = {}, set()
    for style in parse(data).iter(W + "style"):
        ident = style.get(W + "styleId")
        parent = style.find(W + "basedOn")
        parents[ident] = parent.get(W + "val") if parent is not None else None
        own = style.find(f"{W}rPr/{W}vanish")
        if own is not None and off(own):
            parents[ident] = None
        elif own is not None:
            hidden.add(ident)
    result = set()
    for ident in parents:
        at, seen = ident, set()
        while at and at not in seen:
            seen.add(at)
            if at in hidden:
                result.add(ident)
                break
            at = parents.get(at)
    return result


def visible(node, hidden=frozenset(), style=False):
    """Yield text, picture and note events of one story in document order."""
    for child in node:
        if not isinstance(child.tag, str) or child.tag in GONE:
            continue
        if child.tag == MC + "AlternateContent":
            options = [c for c in child if c.tag in (MC + "Choice", MC + "Fallback")]
            full = [o for o in options if any(True for _ in visible(o, hidden, style))]
            if full:
                yield from visible(full[0], hidden, style)
            continue
        if child.tag == W + "r":
            own = child.find(f"{W}rPr/{W}vanish")
            named = child.find(f"{W}rPr/{W}rStyle")
            by_style = style or named is not None and named.get(W + "val") in hidden
            if by_style if own is None else not off(own):
                continue
        if child.tag == W + "p":
            named = child.find(f"{W}pPr/{W}pStyle")
            yield "paragraph", None
            yield from visible(
                child, hidden, named is not None and named.get(W + "val") in hidden
            )
            yield "paragraph", None
        elif child.tag == W + "t":
            yield "text", child.text or ""
        elif child.tag in (A + "blip", VML + "imagedata"):
            if child.get(R + "embed") or child.get(R + "id"):
                yield "picture", None
        elif child.tag in (W + "footnoteReference", W + "endnoteReference"):
            kind = "footnote" if "footnote" in child.tag else "endnote"
            yield "note", (kind, child.get(W + "id"))
        else:
            yield from visible(child, hidden, style)


def read_word(path):
    paragraphs, pictures, notes = [""], 0, []

    def story(root):
        nonlocal pictures
        for event, value in visible(root, hidden):
            if event == "paragraph":
                paragraphs.append("")
            elif event == "text":
                paragraphs[-1] += value
            elif event == "picture":
                pictures += 1
            elif value not in notes:
                notes.append(value)

    with ZipFile(path) as z:
        styles = "word/styles.xml"
        hidden = hidden_styles(z.read(styles)) if styles in z.namelist() else set()
        story(parse(z.read("word/document.xml")))
        for kind in ("footnote", "endnote"):
            name = f"word/{kind}s.xml"
            if name not in z.namelist():
                continue
            wanted = {ident for k, ident in notes if k == kind}
            for entry in parse(z.read(name)):
                if entry.get(W + "id") in wanted:
                    paragraphs.append("")
                    story(entry)
    return [k for p in paragraphs if (k := key(p))], pictures


def read_epub(path):
    """The printed letters in spine order, with and without note markers."""
    full, plain, pictures = [], [], 0

    def walk(el, marker=False):
        nonlocal pictures
        if not isinstance(el.tag, str):
            return
        name = ET.QName(el).localname
        if name == "img":
            pictures += 1
        if el.get("class") == "return":
            return
        marker = marker or el.get(EP + "type") == "noteref"

        def add(value):
            if value:
                full.append(value)
                if not marker:
                    plain.append(value)

        add(el.text)
        for child in el:
            walk(child, marker)
            add(child.tail)

    with ZipFile(path) as z:
        package = parse(z.read("EPUB/content.opf"))
        files = {i.get("id"): i.get("href") for i in package.iter("{*}item")}
        for ref in package.iter("{*}itemref"):
            if ref.get("idref") != "cover":
                walk(parse(z.read("EPUB/" + files[ref.get("idref")])).find("{*}body"))
    return key("".join(full)), key("".join(plain)), pictures


def match(paragraphs, full, plain):
    """Look for every paragraph, preferring the place after the previous one."""
    cursor = 0
    missing, moved = [], 0
    for number, value in enumerate(paragraphs, 1):
        at = plain.find(value, cursor)
        if at < 0:
            if value in plain:
                moved += 1
            elif value not in full:
                missing.append(number)
        elif len(value) >= 20 or at - cursor < 200:
            cursor = at + len(value)
    source = "".join(paragraphs)
    repeated = sum(
        plain.count(value) > max(count, source.count(value))
        for value, count in Counter(p for p in paragraphs if len(p) >= 40).items()
    )
    return missing, moved, repeated


def check_word(path, output, codes, replaced, *, binary=False):
    if binary:
        with open(path, "rb") as f:
            paragraphs = [k for p in doc_paragraphs(f.read()) if (k := key(p))]
        # Pictures and hidden text are not visible to this reader.
        pictures = 0
    else:
        paragraphs, pictures = read_word(path)
    full, plain, shown = read_epub(output)
    missing, moved, repeated = match(paragraphs, full, plain)
    known = EXPLAIN_TEXT | {"changed_hidden_text"} if binary else EXPLAIN_TEXT
    reasons = sorted(codes & known) if missing else []
    if missing and replaced:
        reasons.append("replaced_pages")
    lost = max(0, pictures - shown)
    picture_reasons = sorted(codes & EXPLAIN_PICTURES) if lost else []
    return {
        "method": "word_binary" if binary else "word_xml",
        "paragraphs": len(paragraphs),
        "missing": len(missing),
        "locations": [f"paragraph {n}" for n in missing[:20]],
        "moved": moved,
        "repeated": repeated,
        "pictures": pictures,
        "missingPictures": lost,
        "explanations": reasons + picture_reasons,
        "unexplained": bool(
            missing and not reasons or lost and not picture_reasons or repeated
        ),
    }


def in_pieces(value, text, limit=6):
    """One printed row can cross columns or cells that the eBook keeps apart."""
    for _ in range(limit):
        if value in text:
            return True
        size = next(
            (n for n in range(len(value) - 1, 3, -1) if value[:n] in text), None
        )
        if size is None:
            return False
        value = value[size:]
    return False


def check_pdf(path, output, pictured, partial, removed, replaced):
    full, plain, _ = read_epub(output)
    started = time.monotonic()
    pages = lines = 0
    missing, regions = [], []
    for number, page in enumerate(PdfReader(path).pages, 1):
        if time.monotonic() - started > SECONDS:
            break
        pages += 1
        if number in pictured:
            continue
        for line in page.extract_text().splitlines():
            value = key(line)
            if len(value) < 3:
                continue
            lines += 1
            if value in full or value in plain:
                continue
            if not in_pieces(value, full):
                (regions if number in partial else missing).append(number)
    # Headers and page numbers were removed at the author's request.
    left = max(0, len(missing) - removed)
    reasons = ["running_matter"] * bool(missing and removed)
    if regions:
        reasons.append("region_picture")
    if left and replaced:
        reasons.append("replaced_pages")
    return {
        "method": "pypdf",
        "pagesChecked": pages,
        "lines": lines,
        "missing": left,
        "locations": [f"page {n}" for n in sorted(set(missing))[:20]] if left else [],
        "picturePages": sorted(pictured),
        "linesInPictures": len(regions),
        "explanations": reasons,
        "unexplained": bool(left and not replaced),
    }


def fidelity(path, book, output, *, replaced=False):
    """Return what the original holds that the EPUB does not, or why unknown."""
    try:
        if book.source.format in ("doc", "docx"):
            result = check_word(
                path,
                output,
                {w.code for w in book.warnings},
                replaced,
                binary=book.source.format == "doc",
            )
        elif book.source.format == "pdf":

            def shown(pattern):
                found = (re.match(pattern, a.alt or "") for a in book.assets)
                return {int(m[1]) for m in found if m}

            result = check_pdf(
                path,
                output,
                shown(r"Page (\d+) of the original"),
                shown(r"Part of page (\d+),"),
                (book.source.inventory or {}).get("removedMargins", 0),
                replaced,
            )
        else:
            return {"status": "unavailable"}
    except (
        ValueError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
        OSError,
        RuntimeError,
        BadZipFile,
        ET.XMLSyntaxError,
        PyPdfError,
    ) as exc:
        # A second opinion must never fail an EPUB the other checks verified.
        return {"status": "unavailable", "error": type(exc).__name__}
    unexplained = result.pop("unexplained")
    result["status"] = (
        "review" if unexplained else "explained" if result["explanations"] else "match"
    )
    return result


def attach(report, path, book, output, *, replaced=False):
    """Add the comparison to a QA report, and warn when something is missing."""
    if report.get("layout") == "fixed":
        return report
    report["fidelity"] = fidelity(path, book, output, replaced=replaced)
    if report["fidelity"]["status"] == "review":
        report.setdefault("warnings", []).append(
            {"code": "source_missing", "message": MESSAGE}
        )
    return report
