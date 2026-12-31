"""Word adapters for trusted local manuscripts."""

import os
import re
import subprocess
from copy import deepcopy
from hashlib import sha256
from io import BytesIO
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory
from zipfile import BadZipFile, ZipFile

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_BREAK, WD_LINE_SPACING
from docx.image.exceptions import UnexpectedEndOfFileError, UnrecognizedImageError
from docx.oxml import OxmlElement, parse_xml
from docx.oxml.ns import qn
from docx.shared import Length, Pt, RGBColor
from docx.table import Table
from docx.text.paragraph import Paragraph
from docx.text.parfmt import ParagraphFormat
from docx.text.run import Run as WordRun
from lxml import etree as ET
from PIL import Image, UnidentifiedImageError

from .model import (
    Asset,
    Block,
    Book,
    Cell,
    Metadata,
    Node,
    Run,
    Section,
    Source,
    Style,
    WordLayout,
)
from .reasons import Refusal
from .word_chapters import chapter_line, combine_headings
from .word_layout import cached_contents, inspect_margins, positioned, section_settings
from .word_priority import prioritize_outline
from .word_simplify import NOTICES, Simplifier, w, xpath
from .word_styles import (
    HEADING,
    KINDS,
    LIST_STYLE,
    PROTECTED,
    reference_name,
    reference_only,
    resolved_name,
)

NUMBERED = re.compile(r"(\d{1,3})\s*[.):–—-]\s+(\S.*)")


def numbered_titles(lines):
    """Titles such as "1. The Keeper", when they run through the whole book.

    A list counts up as well, so the numbers must start at 1, never skip, and
    each have a stretch of prose below. Other chapter headings rule this out.
    """
    if any(heading or chapter_line(text) for text, heading in lines if text):
        return frozenset()
    found, words = [], []
    for text, _ in lines:
        match = NUMBERED.fullmatch(text)
        if (
            match
            and len(text) <= 80
            and match[2][0].isupper()
            and text[-1] not in ".,;:"
        ):
            if int(match[1]) != len(found) + 1:
                return frozenset()
            found.append(text)
            words.append(0)
        elif found:
            words[-1] += len(text.split())
    if len(found) < 3 or min(words) < 60:
        return frozenset()
    return frozenset(found)


LIST_FORMATS = {
    "decimal": "decimal",
    "decimalZero": "decimal",
    "lowerLetter": "lower-alpha",
    "upperLetter": "upper-alpha",
    "lowerRoman": "lower-roman",
    "upperRoman": "upper-roman",
}


def preflight(path):
    if path.suffix.lower() != ".docx" or path.stat().st_size > 50_000_000:
        raise Refusal("word_too_large", "Expected a DOCX up to 50 MB")
    try:
        with ZipFile(path) as z:
            from .packages import inspect_package

            if (
                len(z.filelist) > 2000
                or sum(i.file_size for i in z.filelist) > 100_000_000
            ):
                raise Refusal("word_too_large", "DOCX exceeds expansion limits")
            try:
                # Embedded workbooks and objects are never opened or copied.
                inspect_package(z, opaque="word/embeddings/")
            except ValueError as exc:
                raise Refusal("word_unsafe", str(exc)) from exc
            names = set()
            for entry in z.filelist:
                name = entry.filename
                if (
                    name in names
                    or name.startswith("/")
                    or "\\" in name
                    or ".." in PurePosixPath(name).parts
                    or entry.flag_bits & 1
                ):
                    raise Refusal("word_unsafe", "Unsafe archive member")
                names.add(name)
                if name.endswith((".xml", ".rels")):
                    root = ET.fromstring(
                        z.read(name),
                        ET.XMLParser(resolve_entities=False, no_network=True),
                    )
                    if root.getroottree().docinfo.doctype:
                        raise Refusal("word_unsafe", "Unsupported XML doctype")
            if not any(re.fullmatch(r"word/document\d*\.xml", n) for n in names):
                raise Refusal("word_damaged", "Missing Word document")
    except (BadZipFile, ET.XMLSyntaxError) as exc:
        raise Refusal("word_damaged", "Invalid DOCX package") from exc


def document(path):
    try:
        return Document(path)
    except (KeyError, ValueError, AttributeError, OSError) as exc:
        raise Refusal("word_damaged", "Unreadable DOCX parts") from exc


def language_of(path):
    """Read the language Word stored for the default text, such as es or de."""
    preflight(Path(path))
    return default_language(document(path))


def default_language(doc):
    for node in xpath(
        doc.styles.element,
        './w:style[@w:type="paragraph" and @w:default="1"]/w:rPr/w:lang/@w:val'
        "|./w:docDefaults/w:rPrDefault/w:rPr/w:lang/@w:val",
    )[::-1]:
        found = re.fullmatch(r"([a-zA-Z]{2,3})(?:-[a-zA-Z0-9]{1,8})*", node)
        if found:
            return found[1].lower()
    return None


def ancestry(style):
    seen = set()
    while style:
        if style.style_id in seen:
            raise Refusal("word_structure", "Cyclic Word style")
        seen.add(style.style_id)
        yield style
        style = style.base_style


def first(objects, key):
    return next((v for obj in objects if (v := getattr(obj, key)) is not None), None)


def default_format(doc):
    """The spacing Word gives every paragraph that sets none of its own."""
    found = xpath(doc.styles.element, "./w:docDefaults/w:pPrDefault/w:pPr")
    if not found:
        return None
    holder = OxmlElement("w:style")
    holder.append(deepcopy(found[0]))
    return ParagraphFormat(holder)


# Word measures this spacing itself for text pasted from the web.
AUTOMATIC = 14


def paragraph_style(p, defaults=None):
    chain = list(ancestry(p.style))
    formats = [p.paragraph_format, *(s.paragraph_format for s in chain)]
    if defaults is not None:
        formats.append(defaults)
    name = (chain[0].name or "") if chain else ""
    resolved = resolved_name(p, chain)

    def pt(key):
        v = first(formats, key)
        return v.pt if v is not None else None

    def spacing(key, side):
        for node in [p._p, *(s.element for s in chain)]:
            for found in xpath(node, "./w:pPr/w:spacing"):
                if found.get(w(side + "Autospacing")) in ("1", "true", "on"):
                    return AUTOMATIC
                if found.get(w(side)) or found.get(w(side + "Autospacing")):
                    return pt(key)
        return pt(key)

    for node in [p._p, *(s.element for s in chain)]:
        for jc in xpath(node, "./w:pPr/w:jc"):
            value = jc.get(qn("w:val"))
            if value in ("start", "end"):
                rtl = bool(xpath(node, "./w:pPr/w:bidi"))
                jc.set(qn("w:val"), "right" if (value == "end") != rtl else "left")
    align = first(formats, "alignment")
    line = first(formats, "line_spacing")
    fonts = [s.font for s in chain]
    size = first(fonts, "size")
    rule = first(formats, "line_spacing_rule")
    # Word counts in lines of the font, which stand about a fifth above its size.
    ratio = round(line * 1.2, 2) if isinstance(line, float) else None
    if isinstance(line, Length):
        ratio = round(line.pt / (size.pt if size else 12), 2)
        if rule == WD_LINE_SPACING.AT_LEAST:
            ratio = max(ratio, 1.2)
        # An exact height below the text size clips on screens.
        ratio = min(4, max(1, ratio))
    return Style(
        fontFamily=first(fonts, "name"),
        sizePt=size.pt if size else None,
        sourceName=name,
        wordStyle=resolved if resolved != name.strip().casefold() else None,
        alignment=align.name.lower() if align is not None else None,
        indentPt=pt("first_line_indent"),
        leftIndentPt=pt("left_indent"),
        beforePt=spacing("space_before", "before"),
        afterPt=spacing("space_after", "after"),
        lineHeight=ratio or None,
        rightIndentPt=pt("right_indent"),
        color=text_color(fonts),
        allCaps=True if first(fonts, "all_caps") else None,
    )


def contextual(p):
    """Whether Word drops the space next to a paragraph of the same style."""
    for node in [p._p, *(s.element for s in ancestry(p.style))]:
        for found in xpath(node, "./w:pPr/w:contextualSpacing"):
            return found.get(w("val"), "1") not in ("0", "false", "off")
    return False


def has_borders(table):
    """Whether Word draws any line around or inside this table."""
    props = table._tbl.tblPr
    if props is None or not len(props):
        # Rebuilt from a binary DOC, which does not report its borders.
        return True
    nodes = [table._tbl]
    try:
        nodes += [s.element for s in ancestry(table.style)]
    except (KeyError, AttributeError):
        return True
    return any(
        edge.get(w("val")) not in (None, "nil", "none")
        for node in nodes
        for edge in xpath(node, ".//w:tblBorders/*|.//w:tcBorders/*")
    )


def join_drop_caps(body):
    """Return a dropped initial to its word. Word keeps it in a paragraph of its own."""
    for frame in xpath(
        body, './/w:p[w:pPr/w:framePr[@w:dropCap="drop" or @w:dropCap="margin"]]'
    ):
        text = "".join(t.text or "" for t in frame.iter(w("t"))).strip()
        after = frame.getnext()
        start = None if after is None else after.find(w("r"))
        if (
            not 1 <= len(text) <= 3
            or not any(c.isalpha() for c in text)
            or after.tag != w("p")
            or start is None
            or after.find(w("pPr") + "/" + w("framePr")) is not None
            or any(child.tag not in (w("pPr"), w("r")) for child in frame)
        ):
            continue
        look = start.find(w("rPr"))
        for run in list(frame.iterchildren(w("r"))):
            # The large size and the lowered baseline belonged to the frame.
            if (own := run.find(w("rPr"))) is not None:
                run.remove(own)
            if look is not None:
                run.insert(0, deepcopy(look))
            start.addprevious(run)
        frame.getparent().remove(frame)


def cropped(data, sides):
    """The part of a picture that Word shows, without the hidden edges."""
    with Image.open(BytesIO(data)) as img:
        if img.format not in ("PNG", "JPEG", "GIF", "TIFF", "BMP", "WEBP"):
            return data
        width, height = img.size
        left, top, right, bottom = sides
        box = (
            round(width * left),
            round(height * top),
            round(width * (1 - right)),
            round(height * (1 - bottom)),
        )
        if box[2] - box[0] < 1 or box[3] - box[1] < 1:
            return data
        result = BytesIO()
        part = img.crop(box)
        if img.format == "JPEG":
            extra = {"exif": img.info["exif"]} if img.info.get("exif") else {}
            if part.mode not in ("L", "RGB", "CMYK"):
                part = part.convert("RGB")
            part.save(result, "JPEG", quality=92, **extra)
        else:
            if part.mode not in ("1", "L", "LA", "P", "RGB", "RGBA"):
                part = part.convert("RGBA" if "A" in part.getbands() else "RGB")
            part.save(result, "PNG")
        return result.getvalue()


def text_color(fonts):
    """Keep readable text colors. Black and near-white follow the reader's theme."""
    for font in fonts:
        node = font.element.find(f"{qn('w:rPr')}/{qn('w:color')}")
        value = node.get(qn("w:val")) if node is not None else None
        if not value:
            continue
        if not re.fullmatch("[0-9A-Fa-f]{6}", value):
            return None
        channels = [int(value[i : i + 2], 16) / 255 for i in (0, 2, 4)]
        light = [
            c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
            for c in channels
        ]
        luminance = sum(a * b for a, b in zip((0.2126, 0.7152, 0.0722), light))
        if max(channels) < 0.12 or 1.05 / (luminance + 0.05) < 3:
            return None
        return "#" + value.lower()
    return None


def check_children(element, allowed):
    tags = {qn("w:" + tag) for tag in allowed.split()}
    for child in element:
        if child.tag not in tags:
            raise Refusal(
                "word_structure",
                f"Review unsupported Word element {ET.QName(child).localname}",
            )


DOC_MARKERS = {
    "0": "decimal",
    "1": "upperRoman",
    "2": "lowerRoman",
    "3": "upperLetter",
    "4": "lowerLetter",
    "22": "decimalZero",
    "23": "bullet",
    "255": "none",
}


def element(name, parent=None, **values):
    el = OxmlElement("w:" + name)
    for key, value in values.items():
        el.set(w(key), str(value))
    if parent is not None:
        parent.append(el)
    return el


def read_doc(path, directory):
    """Run HWPF's read-only binary parser. It never starts a desktop application."""
    root = Path(__file__).resolve().parents[1]
    jars = root / ".tools" / "poi"
    if not jars.exists():
        raise Refusal("doc_setup", "Run python tools/install_poi.py for DOC files")
    xml = Path(directory) / "prose.xml"
    adapter = root / "tools" / "ReadDoc.java"
    stamp = jars / "ReadDoc.sha256"
    compiled = (
        (jars / "ReadDoc.class").is_file()
        and stamp.is_file()
        and stamp.read_text() == sha256(adapter.read_bytes()).hexdigest()
    )
    try:
        result = subprocess.run(
            [
                "java",
                "-Djava.awt.headless=true",
                "-Xmx384m",
                "-cp",
                str(jars / "*") + os.pathsep + str(jars),
                "ReadDoc" if compiled else str(adapter),
                str(path.resolve()),
                str(xml),
            ],
            timeout=60,
            capture_output=True,
            check=False,
        )
    except FileNotFoundError as exc:
        raise Refusal("doc_setup", "Java is missing") from exc
    except subprocess.TimeoutExpired as exc:
        raise Refusal("doc_damaged", "Apache POI timed out") from exc
    if result.returncode == 3:
        raise Refusal("doc_notes")
    if result.returncode:
        raise Refusal("doc_damaged", "Apache POI could not safely read this DOC")
    return ET.parse(
        xml, ET.XMLParser(resolve_entities=False, no_network=True, huge_tree=True)
    ).getroot()


def normalize(path, directory):
    """Rebuild binary DOC records as DOCX, then let the shared adapter apply its rules."""
    source = read_doc(path, directory)
    doc = Document()
    # The blank template brings spacing that the binary file never had.
    for node in xpath(doc.styles.element, "./w:docDefaults/w:pPrDefault"):
        node.getparent().remove(node)
    doc.core_properties.author = source.get("author", "")[:255]
    doc.core_properties.title = source.get("title", "")[:255]
    styles = {s.name.lower(): s.name for s in doc.styles if s.type == 1}
    notices = {n.get("code") for n in source.iter("notice")}
    numbering = doc.part.numbering_part.element
    lists = {}
    stories = {}

    def number(p, node):
        """Give each list its own definition, one marker format per level."""
        ident = node.get("list")
        fmt = DOC_MARKERS.get(node.get("marker"))
        if not ident or fmt == "none":
            return
        if fmt is None:
            notices.add("changed_list")
            fmt = "bullet"
        if ident not in lists:
            key = 1000 + len(lists)
            abstract = element("abstractNum", abstractNumId=key)
            numbering.insert(0, abstract)
            num = element("num", numbering, numId=key)
            element("abstractNumId", num, val=key)
            lists[ident] = key, abstract
        key, abstract = lists[ident]
        level = node.get("level")
        if not any(lvl.get(w("ilvl")) == level for lvl in abstract):
            element("numFmt", element("lvl", abstract, ilvl=level), val=fmt)
        props = p._p.get_or_add_pPr().get_or_add_numPr()
        props.get_or_add_ilvl().val = int(level)
        props.get_or_add_numId().val = key

    def fill(p, node):
        name = node.get("style", "").strip().casefold()
        if (
            name
            and len(name) <= 100
            and name not in styles
            and name not in {s.name.casefold() for s in doc.styles}
        ):
            styles[name] = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH).name
        p.style = styles.get(name, "Normal")
        outline = int(node.get("outline", "9"))
        if 0 <= outline < 9 or (outline == 9 and HEADING.fullmatch(name)):
            element("outlineLvl", p._p.get_or_add_pPr(), val=outline)
        fmt = p.paragraph_format
        fmt.page_break_before = node.get("pageBefore") == "true"
        for key, name in (
            ("first_line_indent", "indent"),
            ("space_before", "before"),
            ("space_after", "after"),
        ):
            setattr(fmt, key, Pt(int(node.get(name)) / 20))
        if "list" not in node.attrib:
            for key, name in (("left_indent", "left"), ("right_indent", "right")):
                if int(node.get(name)):
                    setattr(fmt, key, Pt(int(node.get(name)) / 20))
        p.alignment = int(node.get("align")) if int(node.get("align")) < 4 else 3
        number(p, node)
        for child in node:
            if child.tag == "page":
                p.add_run().add_break(WD_BREAK.PAGE)
            elif child.tag == "field":
                element("fldChar", p.add_run()._r, fldCharType=child.get("type"))
            elif child.tag == "instruction":
                element("instrText", p.add_run()._r).text = child.text
            elif child.tag == "bookmark":
                element("bookmarkStart", p._p, name=child.get("name"), id=0)
            elif child.tag == "symbol":
                element(
                    "sym",
                    p.add_run()._r,
                    char=child.get("char"),
                    font=child.get("font"),
                )
            elif child.tag == "picture":
                try:
                    shape = p.add_run().add_picture(
                        BytesIO((Path(directory) / child.get("file")).read_bytes())
                    )
                except (UnrecognizedImageError, UnexpectedEndOfFileError, OSError):
                    notices.add("changed_picture_format")
                    continue
                if child.get("alt"):
                    shape._inline.docPr.set("descr", child.get("alt"))
            elif child.tag == "note":
                kind = child.get("kind")
                ident = child.get("id")
                element(kind + "Reference", p.add_run()._r, id=ident)
                root = stories.setdefault(kind, element(kind + "s"))
                para = Paragraph(element("p", element(kind, root, id=ident)), doc)
                para.add_run(child.text)
                notices.add("changed_doc_notes")
            elif child.tag == "run":
                add_text(p, child)

    def add_text(p, child):
        run = p.add_run(child.text)
        for key in (
            "bold",
            "italic",
            "underline",
            "strike",
            "small_caps",
            "all_caps",
            "hidden",
            "superscript",
            "subscript",
        ):
            if child.get(key):
                setattr(run.font, key, True)
            elif key in ("bold", "italic", "underline", "small_caps") and getattr(
                p.style.font, key
            ):
                # POI already resolved the style, including any direct cancellation.
                setattr(run.font, key, False)
        if child.get("font"):
            run.font.name = child.get("font")
        if int(child.get("size")) > 0:
            run.font.size = Pt(int(child.get("size")) / 2)
        if child.get("color"):
            # Word stores the color bytes as blue, green, red.
            value = int(child.get("color")) & 0xFFFFFF
            run.font.color.rgb = RGBColor(
                value & 255, value >> 8 & 255, value >> 16 & 255
            )
        for key, tag in (("deleted", "del"), ("inserted", "ins")):
            if child.get(key):
                holder = element(tag)
                run._r.addprevious(holder)
                holder.append(run._r)
                break

    def fill_table(node):
        # Equal column edges line up across rows. Word lets them drift slightly.
        edges = []
        for value in sorted(
            {
                edge
                for cell in node.iter("cell")
                for left in [int(cell.get("left"))]
                for edge in (left, left + int(cell.get("width")))
            }
        ):
            if not edges or value - edges[-1] > 40:
                edges.append(value)

        def column(value):
            return min(range(len(edges)), key=lambda i: abs(edges[i] - value))

        table = element("tbl", element("body"))
        for row in node:
            tr = element("tr", table)
            if row.get("header"):
                element("tblHeader", element("trPr", tr))
            last = None
            at = 0
            for cell in row:
                left = int(cell.get("left"))
                right = column(left + int(cell.get("width")))
                span = max(1, right - max(at, column(left)))
                at = max(at, column(left)) + span
                if cell.get("covered") and last is not None:
                    last[1] += span
                    target = last[0]
                else:
                    target = element("tc", tr)
                    last = [target, span, cell]
                    element("tcPr", target)
                props = target.find(w("tcPr"))
                for old in list(props):
                    props.remove(old)
                if last[1] > 1:
                    element("gridSpan", props, val=last[1])
                if last[2].get("tall"):
                    element("vMerge", props, val="restart")
                elif last[2].get("below"):
                    element("vMerge", props)
                for child in cell.iter("p"):
                    fill(Paragraph(element("p", target), doc), child)
                if target.find(w("p")) is None:
                    element("p", target)
        doc.element.body.insert(len(doc.element.body) - 1, table)

    section = None
    for node in source:
        if node.tag == "section":
            section = (
                doc.sections[0]
                if section is None
                else doc.add_section(WD_SECTION(int(node.get("start"))))
            )
            section.different_first_page_header_footer = node.get("first") == "true"
            props = section._sectPr
            for name in ("pgNumType", "vAlign"):
                for old in props.findall(w(name)):
                    props.remove(old)
            number_type = element("pgNumType", props)
            fmt = DOC_MARKERS.get(node.get("format"))
            if fmt in (
                "decimal",
                "upperRoman",
                "lowerRoman",
                "upperLetter",
                "lowerLetter",
            ):
                number_type.set(w("fmt"), fmt)
            if node.get("restart"):
                number_type.set(w("start"), node.get("restart"))
            vertical = {"0": "top", "1": "center", "2": "both", "3": "bottom"}
            element("vAlign", props, val=vertical.get(node.get("vertical"), "top"))
        elif node.tag == "table":
            fill_table(node)
        elif node.tag == "p":
            fill(doc.add_paragraph(), node)
    dest = Path(directory) / "prose.docx"
    doc.save(dest)
    if stories:
        with ZipFile(dest, "a") as package:
            for kind, root in stories.items():
                package.writestr("word/" + kind + "s.xml", ET.tostring(root))
    return dest, source.attrib, sorted(notices)


def extract(
    path, *, language, title=None, author=None, cover=None, publisher=None, isbn=None
):
    path = Path(path)
    if path.suffix.lower() == ".doc":
        with path.open("rb") as f:
            if (
                f.read(8) != bytes.fromhex("d0cf11e0a1b11ae1")
                or path.stat().st_size > 50_000_000
            ):
                raise Refusal("doc_damaged", "Expected a legacy Word binary")
        with TemporaryDirectory() as temp:
            normalized, attrs, notices = normalize(path, temp)
            book = extract(
                normalized,
                language=language,
                title=title,
                author=author,
                cover=cover,
                publisher=publisher,
                isbn=isbn,
            )
        book.source = Source(
            inventory=book.source.inventory,
            wordLayout=book.source.wordLayout,
            format="doc",
            id="src" + sha256(path.read_bytes()).hexdigest(),
        )
        for obj in [*book.chapters(), *book.blocks(), *book.assets]:
            obj.sourceRef = "normalized/" + obj.sourceRef
        from .model import WarningItem

        known = {item.code for item in book.warnings}
        for code in notices:
            if code not in known:
                book.warnings.append(
                    WarningItem(
                        code=code, sourceRef=book.source.id, message=NOTICES[code]
                    )
                )
        if attrs.get("margins") == "true":
            book.source.wordLayout.legacyMargins = True
            book.source.wordLayout.pageFields += int(attrs.get("fields", "0"))
            book.warnings.append(
                WarningItem(
                    code="print_margins",
                    sourceRef=book.source.id,
                    message="Print headers and footers are excluded from reflow. Check their contents.",
                )
            )
        book.warnings.append(
            WarningItem(
                code="normalized",
                sourceRef=book.source.id,
                message="Review Apache POI normalization against original DOC",
            )
        )
        return book
    preflight(path)
    doc = document(path)
    language = language or default_language(doc) or "en"
    simplified = []

    def changed(code, ref, message=None):
        simplified.append(
            {"code": code, "sourceRef": ref, "message": message or NOTICES[code]}
        )

    body_xml = doc.element.body
    inventory = {
        name: sum(1 for _ in body_xml.iter(w(name)))
        for name in (
            "p",
            "tbl",
            "drawing",
            "footnoteReference",
            "endnoteReference",
            "hyperlink",
        )
    }
    inventory["textCharacters"] = sum(len(n.text or "") for n in body_xml.iter(w("t")))
    Simplifier(doc.part, "word/document.xml", changed).run(doc.element.body)
    join_drop_caps(body_xml)
    saved_toc = cached_contents(doc)
    # Independent XML traversal after revision/field selection, before grouping.
    expected_pictures = sum(1 for _ in body_xml.iter(w("drawing")))
    expected_text = "".join(t.text or "" for t in body_xml.iter(w("t")))
    generated_numbers = set()
    style_cache = {}
    defaults = default_format(doc)
    page = doc.sections[0]
    column = (
        (page.page_width - page.left_margin - page.right_margin) / 12700
        if None not in (page.page_width, page.left_margin, page.right_margin)
        else None
    )

    def style_for(p, cell=False):
        ppr = p._p.pPr
        signature = cell, ET.tostring(ppr) if ppr is not None else None
        if signature not in style_cache:
            # Table styles set the spacing of cells themselves, usually to none.
            style_cache[signature] = paragraph_style(p, None if cell else defaults)
        return style_cache[signature]

    counted = numbered_titles(
        [
            (p.text.strip(), bool(HEADING.fullmatch(style_for(p).word_name)))
            for p in doc.paragraphs
        ]
    )
    check_children(doc.element.body, "p sectPr tbl")
    meta = Metadata(
        title=title or doc.core_properties.title or None,
        author=author or doc.core_properties.author or None,
        language=language,
        publisher=publisher,
        isbn=isbn,
    )
    sections, styles, toc, warnings = [], {}, [], simplified
    if saved_toc:
        warnings.append(
            {
                "code": "saved_toc",
                "sourceRef": "word/document.xml",
                "message": "Your contents page was kept as text. Its page numbers may no longer match, because eBooks have no fixed pages.",
            }
        )
    assets, files = [], {}
    anchors = {}
    notes = {}
    empty_notes = set()
    layout = WordLayout(sections=section_settings(doc))
    with ZipFile(path) as z:
        inspect_margins(z, layout, warnings)
    stories = {
        rel.reltype.rsplit("/", 1)[-1].removesuffix("s"): rel.target_part
        for rel in doc.part.rels.values()
        if not rel.is_external
    }
    with ZipFile(path) as z:
        for kind in ("footnote", "endnote"):
            name = f"word/{kind}s.xml"
            part = stories.get(kind, doc.part)
            if kind in stories:
                blob = part.blob
            elif name in z.namelist():
                blob = z.read(name)
            else:
                continue
            simplifier = Simplifier(part, name, changed)
            for entry in parse_xml(blob):
                if (
                    entry.tag == w(kind)
                    and entry.get(w("type"), "normal") == "normal"
                    and entry.get(w("id"))
                ):
                    simplifier.run(entry)
                    key = kind + entry.get(w("id"))
                    # Word can leave an automatic reference with no note text.
                    # Only ignore bare placeholders, never custom marks or objects.
                    if (
                        entry.find(".//" + w(kind + "Ref")) is not None
                        and all(child.tag == w("p") for child in entry)
                        and all(
                            child.tag == w("pPr")
                            or (
                                child.tag == w("r")
                                and all(
                                    e.tag in (w("rPr"), w(kind + "Ref"), w("tab"))
                                    or (e.tag == w("t") and not (e.text or "").strip())
                                    for e in child
                                )
                            )
                            for p in entry
                            for child in p
                        )
                    ):
                        empty_notes.add(key)
                    notes[key] = entry

    def asset(data, ref, alt):
        if len(data) > 50_000_000:
            raise Refusal("word_image", "Image too large")
        try:
            with Image.open(BytesIO(data)) as img:
                if img.width * img.height > 40_000_000:
                    raise Refusal("word_image", "Unsupported image dimensions")
                kind = "JPEG" if img.format == "MPO" else img.format
                if kind in ("TIFF", "BMP", "WEBP", "DIB", "PPM"):
                    # Lossless copy, because eBooks cannot show these formats.
                    clean = BytesIO()
                    mode = "RGBA" if "A" in img.getbands() else "RGB"
                    img.convert(mode).save(clean, "PNG")
                    data, kind = clean.getvalue(), "PNG"
                elif kind in ("JPEG", "PNG", "GIF"):
                    img.verify()
                else:
                    raise UnidentifiedImageError(kind)
                size = img.size
        except (Image.DecompressionBombError, SyntaxError) as exc:
            raise Refusal("word_image", "Unreadable image") from exc
        key = (
            sha256(data).hexdigest()
            + "."
            + {"JPEG": "jpg", "PNG": "png", "GIF": "gif"}[kind]
        )
        files[key] = data
        a = Asset(
            id="img" + str(len(assets) + 1),
            key=key,
            mediaType=Image.MIME[kind],
            width=size[0],
            height=size[1],
            alt=alt,
            sourceRef=ref,
        )
        assets.append(a)
        return a.id

    if cover:
        meta.coverAssetId = asset(Path(cover).read_bytes(), "cover", meta.title)
    index = 0
    pending = []
    mark_cache = {}

    # The paragraph above: its style key, its Word style and whether it gives way.
    above = None

    def close_up(p, key):
        """Leave out the space Word leaves out between paragraphs of one style."""
        nonlocal above
        here = key, p._p.style, contextual(p)
        if above and above[1] == here[1]:
            if above[2]:
                styles[above[0]] = styles[above[0]].model_copy(update={"afterPt": 0.0})
            if here[2]:
                styles[key] = styles[key].model_copy(update={"beforePt": 0.0})
        above = here

    def paragraph(p, role=None, refbase="word/document.xml", *, listed=False):
        nonlocal index
        index += 1
        ident = f"b{index}"
        ref = f"{refbase}#p{index}"
        style = f"s{index}"
        styles[style] = style_for(p, cell=role == "paragraph")
        if not role:
            close_up(p, style)
        style_name = styles[style].word_name
        text = p.text.strip()
        check_children(p._p, "pPr r bookmarkStart bookmarkEnd proofErr hyperlink")
        for mark in p._p.iterchildren(w("bookmarkStart")):
            anchors[mark.get(qn("w:name"))] = ident
        drawings = p._p.find(".//" + w("drawing")) is not None
        if drawings:
            rel = xpath(p._p, ".//a:blip")[0].get(qn("r:embed"))
            alt = xpath(p._p, ".//wp:docPr/@descr")
            hidden_edges = [
                max(0, int(sides[0].get(side, "0"))) / 100000 if sides else 0
                for sides in [xpath(p._p, ".//a:srcRect")]
                for side in ("l", "t", "r", "b")
            ]
            try:
                data = doc.part.related_parts[rel].blob
                if any(hidden_edges):
                    data = cropped(data, hidden_edges)
                picture = asset(data, ref, alt[0] if alt else None)
            except (UnidentifiedImageError, OSError, KeyError):
                changed("changed_picture_format", ref)
                return Block(id=ident, style=style, type="paragraph", sourceRef=ref)
            if not alt:
                warnings.append(
                    {
                        "code": "missing_alt",
                        "sourceRef": ref,
                        "message": "Some pictures have no description for readers who can’t see them. You can add one in Word under Alt Text.",
                    }
                )
            shown = [int(v) / 12700 for v in xpath(p._p, ".//wp:extent/@cx")]
            # A picture as wide as the text keeps filling the screen.
            fits = shown and shown[0] > 0 and column and shown[0] < 0.9 * column
            return Block(
                id=ident,
                sourceRef=ref,
                type="image",
                assetId=picture,
                style=style,
                widthPt=round(shown[0], 1) if fits else None,
            )
        match = HEADING.fullmatch(style_name)
        contents = p._p in saved_toc or re.fullmatch(r"toc\s*\d+", style_name)
        level = int(match[1]) if match and text and not role and not contents else None
        runs = []
        excluded = False
        for child in p._p.iterchildren(w("r"), w("hyperlink")):
            link = None
            bookmark = None
            if child.tag == qn("w:hyperlink"):
                check_children(child, "r proofErr")
                link = child.get("href")
                if not link:
                    bookmark = child.get(qn("w:anchor"))
                elements = xpath(child, "./w:r")
            else:
                elements = [child]
            for element in elements:
                check_children(
                    element,
                    "rPr t br cr tab lastRenderedPageBreak footnoteReference footnoteRef endnoteReference endnoteRef",
                )
                r = WordRun(element, p)
                # Identical run properties within the same paragraph style resolve alike.
                run_key = (
                    p._p.style,
                    ET.tostring(element.rPr) if element.rPr is not None else None,
                )
                if run_key not in mark_cache:
                    run_styles = list(ancestry(r.style))
                    direct_fonts = [r.font, *(s.font for s in run_styles)]
                    fonts = [*direct_fonts, *(s.font for s in ancestry(p.style))]
                    hidden = bool(first(fonts, "hidden"))
                    marks = [
                        name
                        for key, name in (
                            ("strike", "strike"),
                            ("double_strike", "strike"),
                            ("bold", "bold"),
                            ("italic", "italic"),
                            ("underline", "underline"),
                            ("superscript", "superscript"),
                            ("subscript", "subscript"),
                            ("small_caps", "smallCaps"),
                        )
                        if first(fonts, key)
                    ]
                    if marks.count("strike") > 1:
                        marks.remove("strike")
                    char_name = (run_styles[0].name or "") if run_styles else ""
                    reference = reference_name(run_styles)
                    family = first(direct_fonts, "name")
                    size = first(direct_fonts, "size")
                    color = text_color(direct_fonts)
                    caps = first(direct_fonts, "all_caps")
                    inline = None
                    if size or family or color or caps or reference:
                        inline = Style(
                            sourceName=char_name,
                            wordStyle=reference
                            if reference != char_name.strip().casefold()
                            else None,
                            fontFamily=family,
                            sizePt=size.pt if size else None,
                            color=color,
                            allCaps=caps or None,
                        )
                    mark_cache[run_key] = hidden, marks, inline
                hidden, marks, inline = mark_cache[run_key]
                if hidden:
                    excluded = True
                    if r.text:
                        changed("changed_hidden_text", ref)
                    continue
                direct = None
                if inline:
                    direct = f"r{index}_{len(runs)}"
                    styles[direct] = inline
                for note in element.iterchildren(
                    w("footnoteReference"), w("endnoteReference")
                ):
                    key = ET.QName(note).localname.removesuffix("Reference") + note.get(
                        qn("w:id")
                    )
                    if key in empty_notes and not note.get(w("customMarkFollows")):
                        continue
                    if key not in notes or key in pending or role == "note":
                        changed("changed_note", ref)
                        continue
                    pending.append(key)
                    runs.append(Run(text=str(len(pending)), noteId=key))
                for i, part in enumerate(r.text.split("\n")):
                    if i:
                        runs.append(Run(**{"break": True}))
                    if part:
                        run = Run(text=part, marks=marks, href=link, style=direct)
                        if bookmark:
                            unresolved.append((run, bookmark))
                        runs.append(run)
        if not excluded:
            expected = "".join(t.text or "" for t in p._p.iter(w("t")))
            actual = "".join(r.text or "" for r in runs if not r.noteId)
            if re.sub(r"[\t\r\n]", "", expected) != re.sub(r"[\t\r\n]", "", actual):
                raise Refusal(
                    "content_check", "Word paragraph differs from visible XML text"
                )
        if (
            not level
            and not role
            and not contents
            and not listed
            and style_name not in PROTECTED
            and styles[style].wordStyle != "body text"
            and len(text) < 100
            and (chapter_line(text) or text in counted)
            and not any(r.href or r.target or r.br or r.noteId for r in runs)
            and not xpath(p._p, "./w:hyperlink")
            and not reference_only(styles, runs)
            and not re.search(r"\s[a-zà-ÿ][^\s]*[.,;]$", text)
            and not re.search(r"(?:\t|\.{2,}|…+)\s*\d+$", text)
        ):
            level = 1
            warnings.append(
                {
                    "code": "inferred_heading",
                    "sourceRef": ref,
                    "message": "Review inferred chapter",
                }
            )
        kind = role or (
            "heading"
            if level
            else KINDS.get(
                style_name,
                "sceneBreak"
                # A lone # is the usual marker in a submitted manuscript.
                if text in ("***", "* * *", "⁂") or text == "#" and not listed
                else "paragraph",
            )
        )
        return Block(
            id=ident, style=style, type=kind, level=level, sourceRef=ref, runs=runs
        )

    def table_rows(table):
        rows = []
        open_cells = {}
        for tr in table._tbl.tr_lst:
            cells = []
            column = sum(int(v) for v in xpath(tr, "./w:trPr/w:gridBefore/@w:val"))
            for tc in tr.tc_lst:
                check_children(tc, "tcPr p")
                merge = xpath(tc, "./w:tcPr/w:vMerge")
                span = tc.grid_span
                blocks = [paragraph(Paragraph(p, doc), "paragraph") for p in tc.p_lst]
                owner = open_cells.get(column)
                if merge and merge[0].get(w("val"), "continue") != "restart" and owner:
                    owner.rowSpan += 1
                    # Word hides text left in a covered cell. Keep it readable.
                    owner.blocks.extend(b for b in blocks if b.runs or b.assetId)
                else:
                    cell = Cell(
                        blocks=blocks,
                        colSpan=span,
                        header=bool(xpath(tr, "./w:trPr/w:tblHeader")),
                    )
                    cells.append(cell)
                    open_cells[column] = cell if merge else None
                column += span
            if cells:
                rows.append(cells)
            else:
                # Every cell continues from above, so the row adds nothing.
                for cell in {id(c): c for c in open_cells.values() if c}.values():
                    cell.rowSpan -= 1
        return rows

    def place(dest, block, marker, position, i):
        """Add a list item below the deepest open list that can hold it."""
        level, fmt, counter, mask = marker
        ordered = fmt != "bullet"
        kind = LIST_FORMATS[fmt] if ordered else None

        def fresh():
            return Block(
                id=f"list{i}",
                wordPosition=position,
                sourceRef=block.sourceRef,
                type="list",
                items=[[block]],
                ordered=ordered,
                listStart=counter if ordered and counter != 1 else None,
                listMask=mask,
                numbering=kind if kind != "decimal" else None,
            )

        holder = dest
        depth = 0
        while depth < level and holder and holder[-1].type == "list":
            holder = holder[-1].items[-1]
            depth += 1
        last = holder[-1] if holder else None
        if (
            last is not None
            and last.type == "list"
            and last.ordered == ordered
            and last.listMask == mask
            and (not ordered or counter == (last.listStart or 1) + len(last.items))
            and (last.numbering or "decimal") == (kind or "decimal")
        ):
            last.items.append([block])
        else:
            holder.append(fresh())

    unresolved = []
    body = []
    numbered = next(
        (
            rel.target_part.element
            for rel in doc.part.rels.values()
            if rel.reltype.endswith("/numbering") and not rel.is_external
        ),
        None,
    )

    from functools import lru_cache

    from .word_numbering import Counters

    counters = Counters(
        numbered,
        {
            s.get(qn("w:styleId")): ident[0]
            for s in doc.styles.element.iterchildren(w("style"))
            if s.get(qn("w:type")) == "numbering"
            and (ident := xpath(s, "./w:pPr/w:numPr/w:numId/@w:val"))
        },
    )
    inherited_numbers = {}

    def numbering(p, style_name):
        """Return the list level and marker format, or None for ordinary text."""
        key = p._p.style
        if key not in inherited_numbers:
            found = [
                node
                for s in ancestry(p.style)
                for node in xpath(s.element, "./w:pPr/w:numPr")
            ]
            idents = [v for n in found for v in xpath(n, "./w:numId/@w:val")]
            # Word links a style to a level inside the list definition itself.
            linked = next(
                (
                    depth
                    for s in ancestry(p.style)
                    if idents
                    and (depth := counters.linked_level(idents[0], s.style_id))
                    is not None
                ),
                None,
            )
            inherited_numbers[key] = found, linked
        direct = list(p._p.pPr.iterchildren(w("numPr"))) if p._p.pPr is not None else []
        match = LIST_STYLE.fullmatch(style_name)
        inherited, linked = inherited_numbers[key]
        num = direct + inherited
        if num:
            levels = [v for node in num for v in xpath(node, "./w:ilvl/@w:val")]
            idents = [v for node in num for v in xpath(node, "./w:numId/@w:val")]
            level = min(8, max(0, int(levels[0]))) if levels else 0
            if linked is not None and not any(
                xpath(node, "./w:ilvl|./w:numId") for node in direct
            ):
                level = linked
            if idents:
                if idents[0] == "0":
                    return None
                fmt = numbering_format(idents[0], level)
                if fmt == "none":
                    return None
                if fmt != "bullet" and fmt not in LIST_FORMATS:
                    changed("changed_list", "word/numbering.xml")
                    fmt = "decimal" if fmt else "bullet"
                # Built-in List Number 2 etc. use separate single-level definitions.
                if match and not direct and not levels:
                    level = int(match[2] or 1) - 1
                return level, fmt, idents[0]
        if match:
            fmt = "bullet" if match[1] == "bullet" else "decimal"
            return int(match[2] or 1) - 1, fmt, style_name
        return None

    @lru_cache(maxsize=4096)
    def numbering_format(ident, level):
        if numbered is None:
            return None
        for _ in range(4):
            abstract = xpath(
                numbered, f'./w:num[@w:numId="{int(ident)}"]/w:abstractNumId/@w:val'
            )
            if not abstract:
                return None
            base = f'./w:abstractNum[@w:abstractNumId="{int(abstract[0])}"]'
            formats = xpath(
                numbered, f'{base}/w:lvl[@w:ilvl="{level}"]/w:numFmt/@w:val'
            )
            if formats:
                return formats[0]
            # A shared list style points at the definition that holds the levels.
            shared = xpath(numbered, base + "/w:numStyleLink/@w:val")
            linked = (
                xpath(
                    doc.styles.element,
                    "./w:style[@w:styleId=$v]/w:pPr/w:numPr/w:numId/@w:val",
                    v=shared[0],
                )
                if shared
                else []
            )
            if not linked:
                return None
            ident = linked[0]
        return None

    for i, (obj, position) in enumerate(positioned(doc, layout, ancestry, first), 1):
        marker = None
        if isinstance(obj, Table):
            rows = table_rows(obj)
            if not any(
                b.assetId or any(r.text for r in b.runs)
                for row in rows
                for cell in row
                for b in cell.blocks
            ):
                changed("changed_empty_table", f"word/document.xml#tbl{i}")
                continue
            block = Block(
                id=f"table{i}",
                type="table",
                rows=rows,
                borderless=not has_borders(obj),
                sourceRef=f"word/document.xml#tbl{i}",
            )
            above = None
        else:
            marker = numbering(obj, style_for(obj).word_name)
            block = paragraph(obj, listed=marker is not None)
            position.contentsEntry = obj._p in saved_toc
            if marker:
                depth, fmt, key = marker
                counter, prefix = counters.advance(key, depth)
                # Keep resolved parent ordinals while the final ordinal advances.
                mask = None
                if fmt == "decimal" and counters.spec(key, depth)[2].endswith(
                    (f"%{depth + 1}.", f"%{depth + 1})")
                ):
                    match = re.fullmatch(
                        r"(\(?(?:[0-9]{1,10}\.){0,8})[0-9]+([.)])", prefix
                    )
                    if match and prefix != f"{counter}.":
                        mask = match[1] + "%1" + match[2]
                marker = (depth, fmt, counter, mask)
                heading = HEADING.fullmatch(styles[block.style].word_name)
                if (
                    heading
                    and not block.level
                    and not block.assetId
                    and not position.contentsEntry
                    and not any(r.text and r.text.strip() for r in block.runs)
                    and fmt != "bullet"
                    and re.search(r"[^\W\d_]{3}", counters.spec(key, depth)[2])
                ):
                    # The printed "Chapter 1" can be nothing but the list label.
                    block.type, block.level = "heading", int(heading[1])
                    block.runs = []
                if block.level:
                    if fmt != "bullet" and prefix.strip():
                        generated_numbers.add(block.id)
                        block.runs.insert(0, Run(text=prefix.strip() + " "))
                    else:
                        changed("changed_list", block.sourceRef)
                    marker = None
        block.wordPosition = position
        if block.type == "caption" and body and body[-1].type == "image":
            body[-1].captionId = block.id
        if marker:
            place(body, block, marker, position, i)
        else:
            body.append(block)

    # Resolve conflicts across the manuscript before splitting it into files.
    title_page = prioritize_outline(body, styles, meta)
    front_label = "Title page" if title_page else meta.title or "Front matter"
    stack = []
    for block in body:
        if not sections or block.level == 1:
            sections.append(
                Section(
                    id=f"c{len(sections) + 1}",
                    role="chapter" if block.level else "front",
                    sourceRef=block.sourceRef,
                    blocks=[],
                )
            )
            node = Node(
                label="".join(r.text or " " for r in block.runs).strip()
                if block.level
                else front_label,
                target=block.id,
            )
            toc.append(node)
            stack = [(1, node)]
        elif block.level:
            while len(stack) > 1 and stack[-1][0] >= block.level:
                stack.pop()
            node = Node(
                label="".join(r.text or " " for r in block.runs).strip(),
                target=block.id,
            )
            stack[-1][1].children.append(node)
            stack.append((block.level, node))
        sections[-1].blocks.append(block)
    if set(notes) - set(pending) - empty_notes:
        changed("changed_note", "word/document.xml")
    for key in pending:
        entry = notes[key]
        check_children(entry, "p")
        paras = [
            paragraph(
                Paragraph(p, doc), "note", "word/" + ET.QName(entry).localname + "s.xml"
            )
            for p in entry
        ]
        if not paras:
            paras = [
                paragraph(Paragraph(OxmlElement("w:p"), doc), "note", "word/notes.xml")
            ]
        content = []
        for n, p in enumerate(paras):
            if n:
                content.append(Run(**{"break": True}))
            content += p.runs
        sections[-1].blocks.append(
            Block(
                id=key,
                type="note",
                sourceRef=paras[0].sourceRef,
                runs=content,
                style=paras[0].style,
            )
        )
    present = {b.id for s in sections for root in s.blocks for b in root.walk()}
    for run, anchor in unresolved:
        if anchors.get(anchor) not in present:
            changed("changed_link", "word/document.xml")
            continue
        run.target = anchors[anchor]
    if not sections:
        raise Refusal("word_empty", "No manuscript text")
    kept = set()
    warnings = [
        item
        for item in warnings
        if not item["code"].startswith("changed_")
        or not (item["code"] in kept or kept.add(item["code"]))
    ]
    book = Book(
        source=Source(
            inventory=inventory,
            wordLayout=layout,
            id="src" + sha256(path.read_bytes()).hexdigest(),
        ),
        metadata=meta,
        styles=styles,
        sections=sections,
        toc=toc,
        warnings=warnings,
        assets=assets,
    )
    combine_headings(book)
    observed = sum(b.type == "image" for b in book.blocks())
    book.source.inventory.update(
        visiblePictures=expected_pictures,
        extractedPictures=observed,
        numberedHeadings=len(generated_numbers),
        notes=len(pending),
    )
    if observed != expected_pictures and "changed_picture_format" not in kept:
        raise Refusal("content_check", "Unaccounted Word pictures")
    # Exclude note numbers and generated list labels from the literal XML check.
    if "changed_hidden_text" not in kept:
        literal = "".join(
            r.text or ""
            for b in book.blocks()
            if b.type != "note"
            for r in b.runs[int(b.id in generated_numbers) :]
            if not r.noteId
        )
        expected = re.sub(r"[\t\r\n]", "", expected_text)
        literal = re.sub(r"[\t\r\n]", "", literal)
        if literal != expected:
            # Vertical merges group covered cell text with its owner.
            from collections import Counter

            if not inventory["tbl"] or Counter(literal) != Counter(expected):
                raise Refusal(
                    "content_check", "Word text differs from the XML inventory"
                )
        book.source.inventory["checkedTextCharacters"] = len(expected)
    book._files = files
    if not any(r.text and r.text.strip() for b in book.blocks() for r in b.runs):
        raise Refusal("word_empty", "No manuscript text")
    return book
