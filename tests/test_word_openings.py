"""Title-page taglines and chapter subtitles in the shared Word path."""

import os
from zipfile import ZipFile

import pytest
from docx import Document
from lxml import etree as ET

from backend.epub import convert
from backend.word import extract
from backend.word_structure import prepare


def manuscript(folder, styled):
    doc = Document()
    doc.core_properties.author = ""
    doc.add_paragraph("The Quiet Coast", "Title" if styled else "Normal")
    doc.add_paragraph("A journey home", "Subtitle" if styled else "Normal")
    doc.add_paragraph("Some journeys take a lifetime to finish.")
    doc.add_paragraph("By Avery Stone" if styled else "Avery Stone")
    if styled:
        doc.add_page_break()
        doc.add_heading("The Last Ferry", 1)
    else:
        doc.add_paragraph("The Last Ferry")
    doc.add_paragraph("Before the first light")
    doc.add_paragraph("We left the harbour before the rain arrived.")
    path = folder / "source.docx"
    doc.save(path)
    return extract(path, language="en")


@pytest.mark.parametrize("styled", [False, True])
def test_title_and_chapter_lines(tmp_path, styled):
    source = manuscript(tmp_path, styled)
    original = source.model_dump_json()
    rows = []
    book, _ = prepare(source, rows=rows)
    assert [r["role"] for r in rows] == [
        "book-title",
        "subtitle",
        "tagline",
        "author-name",
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
    ]
    assert book.metadata.title == "The Quiet Coast"
    assert book.metadata.author == "Avery Stone"
    assert [n.label for n in book.toc] == ["The Quiet Coast", "The Last Ferry"]
    assert not any(n.children for n in book.toc)
    assert [b.runs for b in book.blocks()] == [b.runs for b in source.blocks()]
    assert source.model_dump_json() == original
    assert rows[2]["editable"] and rows[5]["editable"]


def test_number_title_subtitle_and_prose(tmp_path):
    d = Document()
    for line in (
        "Chapter One",
        "The last ferry",
        "Before the first light",
        "We set out just before the storm arrived.",
        "Chapter Two — The Wait",
        "A Storm at Sea",
        "The ship was late.",
    ):
        d.add_paragraph(line)
    path = tmp_path / "numbered.docx"
    d.save(path)
    book, _ = prepare(extract(path, language="en"))
    assert [n.label for n in book.toc] == [
        "Chapter One — The last ferry",
        "Chapter Two — The Wait",
    ]
    assert [b.wordRole for b in book.blocks()] == [
        "chapter-number",
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
    ]


def test_boundaries_and_short_prose(tmp_path):
    d = Document()
    d.add_paragraph("The Coast", "Title")
    d.add_paragraph("A story", "Subtitle")
    d.add_paragraph("© 2026 Avery Stone")
    d.add_paragraph("Avery Stone")
    d.add_heading("Leaving", 1)
    d.add_paragraph("We ran.")
    d.add_paragraph("The doors were already closing.")
    d.add_heading("Returning", 1)
    d.add_heading("The last train", 2)
    d.add_paragraph("We took the last train home.")
    path = tmp_path / "prose.docx"
    d.save(path)
    book, _ = prepare(extract(path, language="en"))
    roles = [b.wordRole for b in book.blocks()]
    assert "tagline" not in roles and "chapter-subtitle" not in roles
    assert roles[2] == "copyright"
    assert roles[5] == "opening-paragraph"
    assert roles[-2] == "section-title"


def test_sentence_case_title_and_emphasized_subtitle(tmp_path):
    d = Document()
    d.core_properties.author = ""
    for line in ("The journey back", "A memoir", "How I found my way.", "Avery Stone"):
        d.add_paragraph(line)
    d.add_page_break()
    d.add_heading("Crossing", 1)
    d.add_paragraph("The bridge was gone.").runs[0].italic = True
    d.add_paragraph("I waited for my eyes to adjust.")
    path = tmp_path / "crossing.docx"
    d.save(path)
    rows = []
    book, _ = prepare(extract(path, language="en"), rows=rows)
    assert [r["role"] for r in rows] == [
        "book-title",
        "subtitle",
        "tagline",
        "author-name",
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
    ]
    assert book.metadata.author == "Avery Stone"


@pytest.mark.parametrize("front", [False, True])
def test_repeated_chapter_pairs_are_not_a_byline(tmp_path, front):
    d = Document()
    d.core_properties.author = ""
    if front:
        for value in (
            "The Quiet Coast",
            "A memoir",
            "Some journeys take a lifetime.",
            "Avery Stone",
        ):
            d.add_paragraph(value)
    for value in (
        "The Last Ferry",
        "Before the first light",
        "We left together in a hurry.",
        "Low Water",
        "Across the River",
        "The sun came out an hour later.",
    ):
        d.add_paragraph(value)
    path = tmp_path / "pairs.docx"
    d.save(path)
    book, _ = prepare(extract(path, language="en"))
    assert book.metadata.author == ("Avery Stone" if front else None)
    assert [n.label for n in book.toc][-2:] == ["The Last Ferry", "Low Water"]
    assert [b.wordRole for b in book.blocks()][-6:] == [
        "chapter-title",
        "chapter-subtitle",
        "opening-paragraph",
    ] * 2


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_exported_openings(tmp_path):
    book = manuscript(tmp_path, False)
    target = tmp_path / "openings.epub"
    report = convert(book, "fiction-hearth", target)
    assert report["epubcheck"] == "passed"
    with ZipFile(target) as z:
        classes = [
            e.get("class", "").split()
            for name in ("title-page", "chapter-1")
            for e in ET.fromstring(z.read(f"EPUB/{name}.xhtml")).find("{*}body")
        ]
        assert "tagline" in classes[2]
        assert "chapter-subtitle" in classes[5]
        assert "opening-paragraph" in classes[6]
        assert ".tagline" in z.read("EPUB/style.css").decode()
