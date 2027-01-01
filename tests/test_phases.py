import os
import re
from pathlib import Path
from zipfile import ZIP_STORED, ZipFile

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.opc.constants import RELATIONSHIP_TYPE as RT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree as ET
from PIL import Image

from backend.epub import build, compare, convert, recommend
from backend.model import Book
from backend.quality import ReviewRequired, qualify
from backend.word import extract
from backend.word_structure import prepare

java = pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="Requires EPUBCheck")


def rewrite(source, dest, patch):
    with ZipFile(source) as z:
        files = {name: z.read(name) for name in z.namelist()}
    patch(files)
    with ZipFile(dest, "x") as z:
        for name, data in files.items():
            z.writestr(name, data)


def rich(folder):
    d = Document()
    d.core_properties.title = "Harbour"
    d.core_properties.author = "Sam"
    d.add_heading("First", 1)
    d.add_heading("A smaller tide", 2)
    d.styles.add_style("Verse", WD_STYLE_TYPE.PARAGRAPH)
    poem = d.add_paragraph("  Near\n    Far", style="Verse")
    poem.runs[0].italic = True
    p = d.add_paragraph("Read ")
    link = OxmlElement("w:hyperlink")
    link.set(
        qn("r:id"),
        p.part.relate_to("https://example.org/", RT.HYPERLINK, is_external=True),
    )
    label = p.add_run("here")
    label.font.name = "Georgia"
    label.font.size = Pt(10)
    link.append(label._r)
    p._p.append(link)
    note = OxmlElement("w:footnoteReference")
    note.set(qn("w:id"), "1")
    p.add_run()._r.append(note)
    d.add_paragraph("One", style="List Number")
    d.add_paragraph("Two", style="List Number")
    t = d.add_table(rows=1, cols=2)
    t.cell(0, 0).text = "West"
    t.cell(0, 1).text = "東"
    img = folder / "art.png"
    Image.new("RGB", (36, 24), "navy").save(img)
    d.add_picture(str(img))
    d.add_paragraph("The water", style="Caption")
    d.add_heading("Last", 1)
    d.add_paragraph("Sunset", style="Quote")
    d.save(folder / "base.docx")

    def patch(f):
        f["word/footnotes.xml"] = (
            b'<w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:footnote w:id="1"><w:p><w:r><w:footnoteRef/><w:t>Low tide</w:t></w:r></w:p></w:footnote></w:footnotes>'
        )
        f["[Content_Types].xml"] = f["[Content_Types].xml"].replace(
            b"</Types>",
            b'<Override PartName="/word/footnotes.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.footnotes+xml"/></Types>',
        )
        key = "word/_rels/document.xml.rels"
        f[key] = f[key].replace(
            b"</Relationships>",
            b'<Relationship Id="rId99" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/footnotes" Target="footnotes.xml"/></Relationships>',
        )

    file = folder / "rich.docx"
    rewrite(folder / "base.docx", file, patch)
    return extract(
        file, language="en", cover=img, publisher="Test House", isbn="9780306406157"
    )


def test_rich(tmp_path):
    b = rich(tmp_path)
    assert Book.model_validate_json(b.model_dump_json()).model_dump() == b.model_dump()
    assert recommend(b) == "fiction-saga"
    assert [x.label for x in b.toc] == ["First", "Last"]
    assert b.toc[0].children[0].label == "A smaller tide"
    assert [
        "".join(r.text or "\n" for r in block.runs)
        for block in b.blocks()
        if block.runs
    ] == [
        "First",
        "A smaller tide",
        "  Near\n    Far",
        "Read here1",
        "One",
        "Two",
        "West",
        "東",
        "The water",
        "Last",
        "Sunset",
        "Low tide",
    ]
    for mode in ("fiction-hearth", "fiction-side-a", "fiction-saga", "preserve"):
        path = tmp_path / (mode + ".epub")
        build(b, mode, path)
        compare(b, path, mode)
        with ZipFile(path) as z:
            root = ET.fromstring(z.read("EPUB/chapter-1.xhtml"))
            assert len(root.findall(".//{*}td")) == 2
            assert len(root.findall(".//{*}li")) == 2
            assert root.find(".//{*}a").get("href") == "https://example.org/"
            assert b"noteref-1" in z.read("EPUB/chapter-2.xhtml")
            assert b"cover-image" in z.read("EPUB/content.opf")
            assert b"9780306406157" in z.read("EPUB/content.opf")
    for key, value in [("version", 2), ("unknown", 1), ("assets", [])]:
        with pytest.raises(ValueError):
            Book.model_validate({**b.model_dump(), key: value})


@java
def test_rich_java(tmp_path):
    report = convert(rich(tmp_path), "preserve", tmp_path / "checked.epub")
    assert report["checks"][-1]["passed"]


@pytest.mark.skipif(
    not Path(".tools/poi").exists(), reason="Run tools/install_poi.py for DOC"
)
@pytest.mark.parametrize("styled", [False, True])
def test_legacy(tmp_path, styled):
    path = Path("tests/fixtures") / ("styled.doc" if styled else "raw.doc")
    before = path.read_bytes()
    b = extract(path, language="en", title="Salt", author="Lee")
    assert b.source.format == "doc"
    assert [n.label for n in b.toc] == ["Chapter One"]
    assert ["".join(r.text or "" for r in block.runs) for block in b.blocks()] == [
        "Chapter One",
        "The sea at noon",
    ]
    assert ("italic" in b.sections[0].blocks[-1].runs[-1].marks) == styled
    assert before == path.read_bytes()
    build(b, "preserve", tmp_path / "doc.epub")
    compare(b, tmp_path / "doc.epub")


def epub2(path):
    with ZipFile(path, "x", ZIP_STORED) as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr(
            "META-INF/container.xml",
            '<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container"><rootfiles><rootfile full-path="book.opf" media-type="application/oebps-package+xml"/></rootfiles></container>',
        )
        z.writestr(
            "book.opf",
            '<package xmlns="http://www.idpf.org/2007/opf" version="2.0" unique-identifier="uid"><metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:title>Water</dc:title><dc:language>en</dc:language><dc:identifier id="uid">water1</dc:identifier></metadata><manifest><item id="ncx" href="toc.ncx" media-type="application/x-dtbncx+xml"/><item id="a" href="a.xhtml" media-type="application/xhtml+xml"/></manifest><spine toc="ncx"><itemref idref="a"/></spine></package>',
        )
        z.writestr(
            "toc.ncx",
            '<ncx xmlns="http://www.daisy.org/z3986/2005/ncx/" version="2005-1"><head><meta name="dtb:uid" content="water1"/></head><docTitle><text>Water</text></docTitle><navMap><navPoint id="n" playOrder="1"><navLabel><text>Water</text></navLabel><content src="A.xhtml"/></navPoint></navMap></ncx>',
        )
        z.writestr(
            "a.xhtml",
            '<html xmlns="http://www.w3.org/1999/xhtml"><head><title>Water</title></head><body><p>Water</p></body></html>',
        )


@java
@pytest.mark.parametrize("version", ["2.0", "3.0"])
def test_native(tmp_path, version):
    source = tmp_path / "in.epub"
    if version == "2.0":
        epub2(source)
    else:
        base = tmp_path / "base.epub"
        build(rich(tmp_path), "fiction-side-a", base)

        def corrupt(f):
            f.pop("mimetype")
            f["EPUB/nav.xhtml"] = f["EPUB/nav.xhtml"].replace(
                b"chapter-1.xhtml", b"Chapter-1.xhtml"
            )
            f["EPUB/content.opf"] = f["EPUB/content.opf"].replace(
                b"image/png", b"image/jpeg"
            )

        rewrite(base, source, corrupt)
    before = source.read_bytes()
    out = tmp_path / "fixed.epub"
    report = qualify(source, out)
    assert report["version"] == version and report["repairs"]
    assert [c["passed"] for c in report["checks"]] == [False, True]
    assert before == source.read_bytes()
    clean = tmp_path / "unchanged.epub"
    assert not qualify(out, clean)["repairs"]
    assert clean.read_bytes() == out.read_bytes()
    if version == "3.0":
        with ZipFile(out) as z:
            assert b"<!DOCTYPE html>" in z.read("EPUB/nav.xhtml")


@java
def test_no_guess(tmp_path):
    src = tmp_path / "src.epub"
    epub2(src)
    broken = tmp_path / "broken.epub"

    def patch(f):
        f["toc.ncx"] = f["toc.ncx"].replace(b"A.xhtml", b"missing.xhtml")

    rewrite(src, broken, patch)
    out = tmp_path / "out.epub"
    with pytest.raises(ReviewRequired):
        qualify(broken, out)
    assert not out.exists()


@java
@pytest.mark.parametrize("file", ["styled.doc", "raw.doc"])
def test_checked_doc(tmp_path, file):
    book = extract(
        Path("tests/fixtures") / file, language="en", author="Lee", title="Harbour"
    )
    report = convert(book, "preserve", tmp_path / "doc.epub")
    assert report["sourceFormat"] == "doc" and report["checks"][0]["passed"]


def test_wrong_reference(tmp_path):
    book = rich(tmp_path)
    book.toc[0].target = "missing"
    with pytest.raises(ValueError, match="Missing reference"):
        Book.model_validate_json(book.model_dump_json())


def test_missing_image_entry(tmp_path):
    from backend.quality import archive, repair

    path = tmp_path / "original.epub"
    build(rich(tmp_path), "fiction-hearth", path)
    data, opf, _ = archive(path)
    xml = ET.fromstring(data[opf])
    entry = xml.find(".//{*}item[@media-type='image/png']")
    entry.getparent().remove(entry)
    data[opf] = ET.tostring(xml)
    changes = repair(data, opf, path)
    assert len(changes) == 1 and changes[0].startswith("Register referenced image")
    assert not repair(data, opf, path)


def test_archive_boundary(tmp_path):
    from backend.quality import archive

    path = tmp_path / "unsafe.epub"
    with ZipFile(path, "x") as z:
        z.writestr("../bad.txt", "test")
    with pytest.raises(ValueError, match="unsafe"):
        archive(path)


def test_asset_roundtrip(tmp_path):
    b = rich(tmp_path)
    restored = Book.restore(b.model_dump_json(), b._files)
    build(restored, "fiction-side-a", tmp_path / "roundtrip.epub")
    compare(b, tmp_path / "roundtrip.epub", "fiction-side-a")
    with pytest.raises(ValueError, match="resource"):
        Book.restore(b.model_dump_json(), {})


def test_template_baselines():
    import json

    from backend.workers.engine import TEMPLATES

    folder = Path("backend/templates")
    dividers = set()
    for template in TEMPLATES:
        directory = folder / template
        art = (directory / "divider.svg").read_bytes()
        svg = ET.fromstring(art)
        assert svg.tag == "{http://www.w3.org/2000/svg}svg"
        assert all(
            ET.QName(el).localname in {"svg", "g", "path", "circle", "ellipse"}
            for el in svg.iter()
        )
        assert art not in dividers
        dividers.add(art)
        assert (
            json.loads((directory / "config.json").read_text(encoding="utf-8-sig"))[
                "id"
            ]
            == template
        )
        with Image.open(directory / "preview.png") as image:
            assert image.width == 420


def test_template_samples_are_current():
    import json
    from base64 import b64encode

    from backend.epub import divider
    from backend.workers.engine import TEMPLATES
    from examples.template_samples import CATALOG, FOLDER, catalog, samples

    found = samples()
    assert set(found) == set(TEMPLATES)
    assert json.loads(CATALOG.read_text(encoding="utf8")) == catalog()
    for template, html in found.items():
        saved = (FOLDER / f"{template}.html").read_text(encoding="utf8")
        assert saved == html, "Run python -m examples.template_samples"
        data = b64encode(divider(template)).decode("ascii")
        assert html.count(f'url("data:image/svg+xml;base64,{data}")') == 1


def test_six_designs_for_each_genre():
    from collections import Counter

    from backend.epub import DESIGNS, GENRES

    counts = Counter(c["genre"] for c in DESIGNS.values())
    assert counts == dict.fromkeys(GENRES, 6)
    for c in DESIGNS.values():
        rules = Path(f"backend/templates/{c['id']}/stylesheet.css").read_text()
        # Fixed black or white text vanishes in a reader's light or dark theme.
        assert not re.search(r"#000|#fff|black|white(?!-)", rules)
        assert not re.search(r"margin[^;]*[: ]-", rules)


def test_each_template_has_its_own_copyright_page():
    from backend.epub import DESIGNS

    pages = {}
    for design in DESIGNS:
        rules = Path(f"backend/templates/{design}/stylesheet.css").read_text("utf8")
        _, found, page = rules.partition("/* Copyright page */")
        assert found, design
        # Layout alone must differ, so a font name cannot make a page distinct.
        page = re.sub(r"font-family:[^;]*;", "", page)
        pages.setdefault(re.sub(r"\s+", " ", page).strip(), []).append(design)
    assert not [names for names in pages.values() if len(names) > 1]


def test_template_titles_clear_the_text():
    """Every kind of opening keeps a pause of several lines below the title."""
    from backend.epub import DESIGNS

    for design in DESIGNS:
        rules = Path(f"backend/templates/{design}/stylesheet.css").read_text("utf8")
        gap = re.search(
            r"(h1 \+ p\.paragraph,[^{]*)\{ margin-top: ([\d.]+)em; \}", rules
        )
        assert gap and float(gap[2]) >= 3, design
        for opening in ("opening-paragraph", "quote", "verse", "list"):
            assert f"h1 + .{opening}" in gap[1], design
        subtitle = re.findall(
            r"^\.chapter-subtitle \{[^}]*margin: 0 0 ([\d.]+)em", rules, re.MULTILINE
        )
        assert subtitle and float(subtitle[-1]) >= 2.7, design


def test_openings_differ_within_each_genre():
    """Three designs per genre change the heading's structure, each differently."""
    from backend.epub import DESIGNS, GENRES

    def structure(rules):
        rules = rules.partition("/* Chapter opening */")[2].partition("@media")[0]
        return (
            "float: left" in rules,
            "overflow: hidden" in rules,
            "border-top" in rules,
            "border-bottom: " in rules,
            bool(re.search(r"border-(left|right): \d", rules)),
            '::before { content: ""' in rules,
            "color: #888" in rules,
            "content: none" in rules,
        )

    changed = {genre: [] for genre in GENRES}
    for design in DESIGNS.values():
        path = Path(f"backend/templates/{design['id']}/stylesheet.css")
        rules = path.read_text("utf8")
        if "/* Chapter opening */" in rules:
            changed[design["genre"]].append(structure(rules))
    for genre, found in changed.items():
        assert len(found) == len(set(found)) == 3, genre


def test_only_short_numerals_are_set_large(tmp_path):
    from docx.enum.style import WD_STYLE_TYPE

    labels = {"7": True, "112": True, "XIV": True, "Chapter Twelve": False}
    d = Document()
    d.styles.add_style("Chapter Number", WD_STYLE_TYPE.PARAGRAPH)
    for label in labels:
        d.add_paragraph(label, "Chapter Number")
        d.add_heading(f"The title after {label}", 1)
        d.add_paragraph("A plain paragraph of the story follows the title.")
    d.save(tmp_path / "numbers.docx")
    book, _ = prepare(extract(tmp_path / "numbers.docx", title="N", language="en"))
    path = tmp_path / "numbers.epub"
    build(book, "fantasy-wingspan", path)
    compare(book, path, "fantasy-wingspan")
    found = {}
    with ZipFile(path) as z:
        for name in z.namelist():
            if name.endswith(".xhtml"):
                for p in ET.fromstring(z.read(name)).iter("{*}p"):
                    names = (p.get("class") or "").split()
                    if "chapter-number" in names:
                        found["".join(p.itertext())] = "numeral" in names
    assert found == labels


@pytest.mark.parametrize("heading", ["Chapter One", "1"])
def test_genre_designs_keep_the_text(heading, tmp_path):
    """Books without a separate title or date line still build in every design."""
    from backend.epub import DESIGNS

    d = Document()
    d.add_heading(heading, 1)
    for line in ("“Quoted opening,” she said, and went on.", "Then more.", "* * *"):
        d.add_paragraph(line)
    d.add_paragraph("A new scene begins here.")
    d.save(tmp_path / "plain.docx")
    book = extract(tmp_path / "plain.docx", title="Plain", author="Lee", language="en")
    book, _ = prepare(book)
    for design in DESIGNS:
        path = tmp_path / f"{design}.epub"
        build(book, design, path)
        compare(book, path, design)
        with ZipFile(path) as z:
            assert (
                z.read("EPUB/divider.svg")
                == Path(f"backend/templates/{design}/divider.svg").read_bytes()
            )
            assert b'url("divider.svg")' in z.read("EPUB/style.css")
            package = ET.fromstring(z.read("EPUB/content.opf"))
            item = package.find(".//{*}item[@href='divider.svg']")
            assert item is not None and item.get("media-type") == "image/svg+xml"
    path = tmp_path / "preserve.epub"
    build(book, "preserve", path)
    with ZipFile(path) as z:
        assert "EPUB/divider.svg" not in z.namelist()
        assert b"divider.svg" not in z.read("EPUB/style.css")


def test_bookmark_link(tmp_path):
    d = Document()
    p = d.add_heading("Anchor", 1)
    start = OxmlElement("w:bookmarkStart")
    start.set(qn("w:name"), "target")
    start.set(qn("w:id"), "1")
    end = OxmlElement("w:bookmarkEnd")
    end.set(qn("w:id"), "1")
    p._p.append(start)
    p._p.append(end)
    p = d.add_paragraph()
    link = OxmlElement("w:hyperlink")
    link.set(qn("w:anchor"), "target")
    link.append(p.add_run("Back")._r)
    p._p.append(link)
    d.save(tmp_path / "a.docx")
    b = extract(tmp_path / "a.docx", language="en", title="Book", author="Lee")
    assert b.sections[0].blocks[1].runs[0].target == "b1"


@java
def test_repair_disabled(tmp_path):
    src = tmp_path / "broken.epub"
    epub2(src)
    out = tmp_path / "result.epub"
    with pytest.raises(ReviewRequired) as err:
        qualify(src, out, auto=False)
    assert not err.value.report["repairs"] and not out.exists()
