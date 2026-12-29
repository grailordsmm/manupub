"""Mixed-style boundaries and reader safety, using synthetic Word manuscripts."""

from zipfile import ZipFile

from docx import Document
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Pt
from lxml import etree as ET

from backend.chapters import preserve_structure
from backend.epub import build
from backend.word import extract
from backend.word_structure import prepare

PROSE = "The boat drifted slowly around the bend in the river. " * 6


def read(doc, folder):
    path = folder / "test.docx"
    doc.save(path)
    return extract(path, language="en", title="A voyage", author="Jo")


def outlined(doc, text, level=2):
    p = doc.add_paragraph(text)
    outline = OxmlElement("w:outlineLvl")
    outline.set(qn("w:val"), str(level - 1))
    p._p.get_or_add_pPr().append(outline)
    return p


def test_title_and_chapter_sequence_outrank_stray_word_outline(tmp_path):
    d = Document()
    d.core_properties.author = "Ada Lake"
    d.add_paragraph()
    for value in ("Voyage:", "Over the Sea", "Ada Lake"):
        outlined(d, value).alignment = 1
    d.add_page_break()
    outlined(d, "Chapter 1")
    outlined(d, PROSE)
    outlined(d, "Silence.")
    outlined(d, "“Where are we?”", 1)
    d.add_heading("A real question?", 2)
    d.add_paragraph(PROSE)
    d.add_page_break()
    outlined(d, "Chapter 2")
    d.add_paragraph(PROSE)
    d.add_page_break()
    d.add_paragraph("Chapter 3")
    d.add_paragraph(PROSE)
    d.add_page_break()
    outlined(d, "Appendix", 1)
    outlined(d, "Crew", 1)
    outlined(d, "Captain")
    d.add_paragraph(PROSE)
    outlined(d, "***", 1)
    d.add_paragraph(PROSE)
    d.add_heading("Afterword", 1)
    d.add_paragraph(PROSE)
    path = tmp_path / "source.docx"
    d.save(path)
    book = extract(path, language="en")
    assert book.metadata.title == "Voyage: Over the Sea"
    assert extract(path, language="en", title="Chosen").metadata.title == "Chosen"
    before = book.model_dump_json()
    styled = prepare(book)[0]
    for model in (styled, preserve_structure(book, styled)):
        assert [n.label for n in model.toc] == [
            "Title page",
            "Chapter 1",
            "Chapter 2",
            "Chapter 3",
            "Appendix",
            "Afterword",
        ]
        assert not model.toc[0].children
        assert [n.label for n in model.toc[1].children] == ["A real question?"]
        assert [n.label for n in model.toc[4].children] == ["Crew"]
        assert model.toc[4].children[0].children[0].label == "Captain"
        assert [b.wordRole for b in model.sections[0].blocks if b.runs] == [
            "book-title",
            "subtitle",
            "author-name",
        ]
        assert sum(b.type == "sceneBreak" for b in model.blocks()) == 1
        assert [b.runs for b in model.blocks()] == [b.runs for b in book.blocks()]
    assert book.model_dump_json() == before
    for mode, model in (("preserve", book), ("fiction-expedition", styled)):
        output = tmp_path / f"{mode}.epub"
        build(model, mode, output)
        with ZipFile(output) as z:
            title = ET.fromstring(z.read("EPUB/title-page.xhtml")).find("{*}body")
            assert title.get("{http://www.idpf.org/2007/ops}type") == "titlepage"
            assert "Chapter 1" not in "".join(title.itertext())
            chapter = ET.fromstring(z.read("EPUB/chapter-1.xhtml"))
            assert chapter.find(".//{*}h1").text == "Chapter 1"
            assert len(chapter.findall(".//{*}h2")) == 1


def test_unconfirmed_nested_numbers_are_not_chapter_starts(tmp_path):
    d = Document()
    d.add_heading("Part One", 1)
    d.add_heading("Chapter 1", 2)
    d.add_paragraph(PROSE)
    d.add_heading("Chapter 2", 2)
    d.add_paragraph(PROSE)
    d.add_heading("Contents", 1)
    outlined(d, "Chapter 3")
    outlined(d, "Chapter 4")
    book = read(d, tmp_path)
    assert [n.label for n in book.toc] == ["Part One", "Contents"]
    assert [len(n.children) for n in book.toc] == [2, 2]


def test_chapter_sequence_with_named_headings_and_prose_spill(tmp_path):
    d = Document()
    d.add_heading("Chapter I: Low Tide", 1)
    d.add_heading(PROSE, 2)
    d.add_heading("No one spoke.", 2)
    d.add_paragraph(PROSE)
    d.add_heading("Chapter II: The Storm", 2)
    d.add_paragraph(PROSE)
    d.add_heading("Appendix", 1)
    d.add_heading("A chart", 2)
    d.add_heading("Wind", 4)
    d.add_heading("Current", 4)
    book = read(d, tmp_path)
    for model in (book, prepare(book)[0]):
        assert [n.label for n in model.toc] == [
            "Chapter I: Low Tide",
            "Chapter II: The Storm",
            "Appendix",
        ]
        assert not model.toc[0].children
        assert [b.level for b in model.sections[-1].blocks] == [1, 2, 3, 3]


def test_mixed_heading_series_and_nested_marker(tmp_path):
    d = Document()
    d.add_paragraph()
    d.add_paragraph("The Coast of Stone", "List Paragraph").alignment = 1
    d.add_paragraph(PROSE)
    for name in ("Sand", "Ice", "Mist"):
        d.add_heading("The Coast of " + name, 1)
        d.add_paragraph(PROSE)
    d.add_paragraph()
    d.add_paragraph(" " * 24 + "The Coast of Stars")
    d.add_paragraph("A place of light.")
    d.add_paragraph("Chapter 1")
    d.add_paragraph(PROSE)
    d.add_paragraph("The Coast of Clouds", "List Number")
    d.add_paragraph("The Coast of Rivers is where we lived.").alignment = 1
    d.add_paragraph(PROSE)
    d.add_heading("Chapter 2", 1)
    d.add_paragraph(PROSE)
    book = read(d, tmp_path)
    before = book.model_dump_json()
    styled = prepare(book)[0]
    for model in (styled, preserve_structure(book, styled)):
        assert [n.label for n in model.toc[1:]] == [
            "The Coast of Stone",
            "The Coast of Sand",
            "The Coast of Ice",
            "The Coast of Mist",
            "The Coast of Stars",
            "Chapter 2",
        ]
        assert [n.label for n in model.toc[-2].children] == ["Chapter 1"]
        assert [b.runs for b in model.blocks()] == [b.runs for b in book.blocks()]
    assert book.model_dump_json() == before
    output = tmp_path / "spaced.epub"
    build(preserve_structure(book, styled), "preserve", output)
    with ZipFile(output) as z:
        assert b"h1.word-spaced-title" in z.read("EPUB/style.css")


def test_preserved_front_and_back_matter_and_display_lines(tmp_path):
    d = Document()
    title = d.add_paragraph("A voyage")
    title.runs[0].font.size = Pt(96)
    for _ in range(10):
        d.add_paragraph()
    for line in (
        "Copyright",
        "No part of this book may be copied under",
        "law.",
        "ISBN:",
    ):
        d.add_paragraph(line).alignment = 1
    for line in ("Introduction", "Preface"):
        d.add_paragraph(line)
        d.add_paragraph(PROSE).paragraph_format.left_indent = Pt(72)
    moment = d.add_paragraph("Three years ago")
    moment.alignment = 1
    moment.runs[0].font.size = Pt(40)
    d.add_paragraph(PROSE)
    for line in ("Chapter 1", "Chapter 2", "Afterword"):
        d.add_paragraph(line)
        d.add_paragraph(PROSE)
    original = read(d, tmp_path)
    styled = prepare(original)[0]
    kept = preserve_structure(original, styled)
    assert [n.label for n in kept.toc][1:] == [
        "Introduction",
        "Preface",
        "Chapter 1",
        "Chapter 2",
        "Afterword",
    ]
    by_text = {"".join(r.text or "" for r in b.runs): b for b in styled.blocks()}
    assert by_text["Three years ago"].wordRole == "section-title"
    assert by_text["law."].wordRole == by_text["ISBN:"].wordRole == "copyright"
    assert [b.style for b in kept.blocks()] == [b.style for b in original.blocks()]
    output = tmp_path / "book.epub"
    build(kept, "preserve", output)
    with ZipFile(output) as z:
        css = z.read("EPUB/style.css").decode()
        assert "min(8rem, max(2rem, 7vw))" in css
        assert "min(6em, 12%)" in css
        assert "p:empty + p:empty + p:empty" in css
        assert "overflow-wrap: break-word" in css


def test_empty_automatic_note_does_not_erase_a_real_note(tmp_path):
    d = Document()
    for i in ("1", "2"):
        ref = OxmlElement("w:footnoteReference")
        ref.set(qn("w:id"), i)
        d.add_paragraph("A passage.").add_run()._r.append(ref)
    path = tmp_path / "notes.docx"
    d.save(path)
    with ZipFile(path, "a") as z:
        z.writestr(
            "word/footnotes.xml",
            """
        <w:footnotes xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">
          <w:footnote w:id="1"><w:p><w:r><w:footnoteRef/><w:tab/></w:r></w:p></w:footnote>
          <w:footnote w:id="2"><w:p><w:r><w:footnoteRef/><w:t>See the map.</w:t></w:r></w:p></w:footnote>
        </w:footnotes>""",
        )
    source = extract(path, language="en")
    assert [
        (r.text, r.noteId) for b in source.blocks() for r in b.runs if r.noteId
    ] == [("1", "footnote2")]
    assert [b.runs[0].text for b in source.blocks() if b.type == "note"] == [
        "See the map."
    ]
    assert not any(w.code == "changed_note" for w in source.warnings)


def test_decimal_list_keeps_parent_counter_and_literal_text(tmp_path):
    d = Document()
    root = d.part.numbering_part.element
    for tag, attrs in [
        ("abstractNum", {"abstractNumId": "100"}),
        ("num", {"numId": "100"}),
    ]:
        node = OxmlElement("w:" + tag)
        for k, v in attrs.items():
            node.set(qn("w:" + k), v)
        root.append(node)
    root[-2].append(
        ET.fromstring("""
        <w:lvl xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main" w:ilvl="1">
            <w:start w:val="3"/><w:numFmt w:val="decimal"/><w:lvlText w:val="(%1.%2)"/>
        </w:lvl>""")
    )
    ref = OxmlElement("w:abstractNumId")
    ref.set(qn("w:val"), "100")
    root[-1].append(ref)
    for text in ("(1.3) Typed", "Following"):
        num = d.add_paragraph(text)._p.get_or_add_pPr().get_or_add_numPr()
        num.get_or_add_numId().val = 100
        num.get_or_add_ilvl().val = 1
    source = read(d, tmp_path)
    out = tmp_path / "list.epub"
    build(source, "preserve", out)
    with ZipFile(out) as z:
        body = next(
            z.read(p)
            for p in z.namelist()
            if p.endswith(".xhtml") and b"Typed" in z.read(p)
        )
        assert b'data-marker="(1.3)"' in body and b'data-marker="(1.4)"' in body
        assert b"(1.3) Typed" in body
