"""Synthetic Word gallery, outline and unstyled chapter regressions."""

import os
from hashlib import sha256

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt

from backend.ai.engine import styling
from backend.epub import build, compare, convert
from backend.model import Book
from backend.word import element, extract
from backend.word_structure import prepare


def read(doc, folder):
    path = folder / "input.docx"
    doc.save(path)
    before = sha256(path.read_bytes()).digest()
    source = extract(path, language="en", author="A. Reader")
    assert sha256(path.read_bytes()).digest() == before
    return Book.restore(source.model_dump_json(), source._files)


def gallery():
    doc = Document()
    doc.core_properties.title = "Northern Sound"
    doc.add_paragraph("Northern Sound", "Title")
    doc.add_paragraph("A voyage", "Subtitle")
    doc.add_heading("The harbour", 1)
    doc.add_paragraph("The night before", "Subtitle")
    doc.add_paragraph("The boat had just arrived.", "No Spacing")
    doc.add_heading("The pier", 2)
    p = doc.add_paragraph("We read ", "Normal")
    for name in (
        "Subtle Emphasis",
        "Emphasis",
        "Intense Emphasis",
        "Strong",
        "Subtle Reference",
        "Intense Reference",
        "Book Title",
    ):
        p.add_run(name, name)
        p.add_run(" ")
    p.add_run("quietly.", "Strong").bold = False
    doc.add_paragraph("Chapter One", "Quote")
    doc.add_paragraph("Chapter Two", "Intense Quote")
    doc.add_paragraph("Chapter Three", "List Paragraph")
    doc.add_paragraph("Chapter Four", "List Bullet")
    return doc


def test_missing_default_styles(tmp_path):
    d = Document()
    d.styles["Default Paragraph Font"].delete()
    d.styles["Normal"].delete()
    d.add_paragraph("Chapter One")
    p = d.add_paragraph("It was ")
    p.add_run("dark.").italic = True
    source = read(d, tmp_path)
    assert source.toc[0].label == "Chapter One"
    assert source.sections[0].blocks[1].runs[-1].marks == ["italic"]


def test_gallery_roles_and_inline_marks(tmp_path):
    source = read(gallery(), tmp_path)
    assert [n.label for n in source.toc] == ["Northern Sound", "The harbour"]
    assert styling(source) == "formatted"
    book, _ = prepare(source)
    assert [n.label for n in book.toc[-1].children] == ["The pier"]
    blocks = [b for s in book.sections for b in s.blocks]
    assert [b.wordRole for b in blocks] == [
        "book-title",
        "subtitle",
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
        "section-title",
        "opening-paragraph",
        "quote",
        "quote",
        "list",
        "list",
    ]
    assert blocks[-2].type == "paragraph"  # No invented bullet.
    assert blocks[-1].type == "list" and not blocks[-1].ordered
    inline = {r.text: set(r.marks) for r in blocks[6].runs}
    assert inline["Subtle Emphasis"] == inline["Emphasis"] == {"italic"}
    assert inline["Intense Emphasis"] == {"bold", "italic"}
    assert inline["Strong"] == {"bold"} and not inline["quietly."]
    assert inline["Subtle Reference"] == {"smallCaps", "underline"}
    assert inline["Intense Reference"] == {"smallCaps", "underline", "bold"}
    assert inline["Book Title"] == {"smallCaps", "bold"}
    assert [b.runs for b in book.blocks()] == [b.runs for b in source.blocks()]
    for mode, result in (("preserve", source), ("fiction-hearth", book)):
        output = tmp_path / (mode + ".epub")
        build(result, mode, output)
        compare(result, output, mode)


def test_derived_styles_direct_outline_and_resets(tmp_path):
    d = Document()
    for name, base in (
        ("Opening", "Heading 1"),
        ("Citation", "Quote"),
        ("Aside", "Heading 2"),
        ("Cover", "Title"),
    ):
        d.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH).base_style = d.styles[base]
    d.add_paragraph("The sound", "Cover")
    d.add_paragraph("Low water", "Opening")
    d.add_paragraph("Chapter 12", "Citation")
    p = d.add_paragraph("Plain prose.", "Aside")
    element("outlineLvl", p._p.get_or_add_pPr(), val=9)
    p = d.add_paragraph("A detail")
    element("outlineLvl", p._p.get_or_add_pPr(), val=1)
    p = d.add_paragraph("Deep detail")
    element("outlineLvl", p._p.get_or_add_pPr(), val=8)
    d.add_paragraph("Another detail", "Aside")
    run = d.add_paragraph().add_run("Small print.", "Emphasis")
    d.styles["Emphasis"].font.size = Pt(9)
    d.styles["Emphasis"].font.name = "Georgia"
    run.italic = False
    source = read(d, tmp_path)
    assert styling(source) == "formatted"
    assert [b.level for b in source.blocks()] == [None, 1, None, None, 2, 6, 2, None]
    assert source.styles["s2"].sourceName == "Opening"
    assert [n.label for n in source.toc[-1].children] == ["A detail", "Another detail"]
    rows = []
    book, _ = prepare(source, rows=rows)
    assert [r["role"] for r in rows[:3]] == ["book-title", "chapter-title", "quote"]
    assert all(r["confidence"] == "high" for r in rows[:3])
    r = list(book.blocks())[-1].runs[0]
    assert "italic" not in r.marks
    assert book.styles[r.style].sizePt == 9
    assert book.styles[r.style].fontFamily == "Georgia"


def test_inherited_list_numbering_and_cancellation(tmp_path):
    d = Document()
    style = d.styles.add_style("Steps", WD_STYLE_TYPE.PARAGRAPH)
    style.base_style = d.styles["List Paragraph"]
    props = style.element.get_or_add_pPr().get_or_add_numPr()
    props.get_or_add_numId().val = 5
    d.add_paragraph("Chapter 1", style)
    d.add_paragraph("Chapter 2", style)
    p = d.add_paragraph("Unnumbered text.", style)
    p._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 0
    book = read(d, tmp_path)
    items, plain = book.sections[0].blocks
    assert items.type == "list" and items.ordered and len(items.items) == 2
    assert plain.type == "paragraph"


def test_list_style_levels_and_explicit_heading_numbering(tmp_path):
    d = Document()
    head = d.add_heading("First crossing", 1)
    head._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 5
    d.add_paragraph("One", "List Number")
    d.add_paragraph("Chapter Two", "List Number 2")
    d.add_paragraph("Three", "List Number")
    source = read(d, tmp_path)
    heading, items = source.sections[0].blocks
    assert heading.level == 1 and len(source.toc) == 1
    assert items.ordered and len(items.items) == 2
    assert items.items[0][1].type == "list" and items.items[0][1].ordered
    assert source.toc[0].label == "1. First crossing"
    assert heading.runs[0].text == "1. "
    assert items.listStart == 2


def test_plain_sentence_case_chapters_and_dialogue(tmp_path):
    d = Document()
    for title in ("Where the sea begins", "Under the old bridge"):
        d.add_paragraph(title)
        d.add_paragraph("“Will we get there in time?”")
        d.add_paragraph("Nobody had an answer for her.")
        d.add_paragraph()
    source = read(d, tmp_path)
    assert styling(source) == "raw"
    assert len(source.sections) == 1
    result, _ = prepare(source)
    assert [n.label for n in result.toc] == [
        "Where the sea begins",
        "Under the old bridge",
    ]
    assert [b.runs for b in result.blocks()] == [b.runs for b in source.blocks()]


def test_character_references_are_not_structural_styles(tmp_path):
    d = Document()
    d.add_paragraph("Title page", "Title")
    d.add_paragraph("A collection", "Subtitle")
    d.add_paragraph("We discussed the following book.")
    d.add_paragraph().add_run("A Distant Harbour", "Book Title")
    d.add_paragraph("We remembered reading it at school.")
    citation = d.styles.add_style("My references", WD_STYLE_TYPE.CHARACTER)
    citation.base_style = d.styles["Intense Reference"]
    d.add_paragraph().add_run("More Reading", citation)
    d.add_paragraph("There was plenty left to read.")
    source = read(d, tmp_path)
    assert styling(source) == "partially_formatted"
    assert (
        source.styles[list(source.blocks())[5].runs[0].style].word_name
        == "intense reference"
    )
    book, _ = prepare(source)
    assert len(book.sections) == 1
    assert [b.wordRole for b in book.blocks()][2:] == ["body-paragraph"] * 5


def test_styled_front_without_headings_is_not_raw(tmp_path):
    d = Document()
    d.add_paragraph("Northern Sound", "Title")
    d.add_paragraph("A collection", "Subtitle")
    d.add_paragraph("The day started well.")
    assert styling(read(d, tmp_path)) == "partially_formatted"


def test_weak_title_patterns_do_not_override_explicit_structure(tmp_path):
    d = Document()
    d.add_heading("My travels", 1)
    for line in ("Just before dawn", "On the way home"):
        d.add_paragraph()
        d.add_paragraph(line)
        d.add_paragraph("I made a note of the time.")
    assert [n.label for n in prepare(read(d, tmp_path))[0].toc] == ["My travels"]


def test_split_sentence_case_titles(tmp_path):
    d = Document()
    for i, title in enumerate(("Where the story started", "Back at the farm"), 1):
        d.add_paragraph(f"Chapter {i}")
        d.add_paragraph(title)
        d.add_paragraph("We waited for the storm to pass.")
    d.add_paragraph("Chapter 3")
    d.add_paragraph("A final word", "Subtitle")
    d.add_paragraph("The skies cleared.")
    source = read(d, tmp_path)
    for book in (source, prepare(source)[0]):
        assert [n.label for n in book.toc] == [
            "Chapter 1 — Where the story started",
            "Chapter 2 — Back at the farm",
            "Chapter 3",
        ]


def test_localized_gallery_names_and_toc(tmp_path):
    d = Document()
    d.styles["Quote"].name = "Zitat"
    d.styles["Title"].name = "Titel"
    d.add_paragraph("Nacht", "Titel")
    d.add_paragraph("Contents", "TOC Heading")
    d.add_paragraph("Chapter 7", "Zitat")
    d.add_heading("The beginning", 1)
    d.add_paragraph("Meanwhile the sun was setting.")
    source = read(d, tmp_path)
    assert [b.type for b in source.blocks()] == [
        "paragraph",
        "paragraph",
        "quote",
        "heading",
        "paragraph",
    ]
    assert [b.wordRole for b in prepare(source)[0].blocks()][:3] == [
        "book-title",
        "contents-title",
        "quote",
    ]


def test_no_false_chapters_in_plain_prose(tmp_path):
    d = Document()
    for line in (
        "Ch. 1 — Low water",
        "Chapter 2 explains why we left!",
        "A few more lines follow here.",
        "1",
        "2",
        "3",
        "The boat set out for home.",
        "Ch. 2 — The crossing",
        "Nobody spoke on the way.",
    ):
        d.add_paragraph(line)
    source = read(d, tmp_path)
    assert styling(source) == "raw"
    for book in (source, prepare(source)[0]):
        assert [n.label for n in book.toc] == [
            "Ch. 1 — Low water",
            "Ch. 2 — The crossing",
        ]


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize("mode", ["preserve", "fiction-hearth"])
def test_checked_word_gallery(tmp_path, mode):
    source = read(gallery(), tmp_path)
    assert convert(source, mode, tmp_path / "out.epub")["epubcheck"] == "passed"
