"""Designs applied to unformatted manuscripts, and the preview before converting."""

import json
from pathlib import Path

import pytest
from docx import Document

from backend.epub import DESIGNS
from backend.stylesheet import class_names
from backend.word import extract
from backend.word_elements import DATELINE
from backend.word_structure import clean_typing, prepare
from backend.workers import engine

RAW = [
    "NOBODY",
    "ilessie white",
    None,
    "Nobody",
    "Monday, 6:42 a.m.",
    "",
    "\tThe rain had not stopped for a week.",
    "",
    "\tShe waited by the door and counted.",
    "",
    "    Nobody came up the stairs.",
    "",
    "",
    "\tBy morning the street was dry.",
    None,
    "Detective Davis",
    "",
    "“You kept it,” a woman said from the hall.",
    "",
    "He did not answer her at all.",
]


def manuscript(path, lines=RAW):
    doc = Document()
    for line in lines:
        doc.add_page_break() if line is None else doc.add_paragraph(line)
    doc.save(path)
    return path


def described(book):
    return [
        (b.wordRole, "".join(r.text or "\n" for r in b.runs)) for b in book.blocks()
    ]


def test_unformatted_manuscript_takes_a_design(tmp_path):
    source = extract(manuscript(tmp_path / "raw.docx"), language="en")
    before = source.model_dump_json()
    book, _ = prepare(source)
    assert (book.metadata.title, book.metadata.author) == ("NOBODY", "ilessie white")
    assert described(clean_typing(book)) == [
        ("book-title", "NOBODY"),
        ("author-name", "ilessie white"),
        ("chapter-title", "Nobody"),
        ("chapter-subtitle", "Monday, 6:42 a.m."),
        ("opening-paragraph", "The rain had not stopped for a week."),
        ("body-paragraph", "She waited by the door and counted."),
        ("body-paragraph", "Nobody came up the stairs."),
        # Two blank lines stand out from the usual one, so the pause stays.
        (None, ""),
        ("body-paragraph", "By morning the street was dry."),
        ("chapter-title", "Detective Davis"),
        ("opening-paragraph", "“You kept it,” a woman said from the hall."),
        ("body-paragraph", "He did not answer her at all."),
    ]
    assert source.model_dump_json() == before


def test_a_rare_blank_line_is_kept(tmp_path):
    lines = ["Chapter 1", "It rained.", "It poured.", "", "Later it stopped.", "Good."]
    book, _ = prepare(extract(manuscript(tmp_path / "raw.docx", lines), language="en"))
    assert [t for _, t in described(clean_typing(book))] == lines


def test_a_narrator_can_head_several_chapters(tmp_path):
    lines = []
    for place in ("Naples, June 1987", "Rome, July 1987"):
        for name in ("Detective Davis", "Nobody"):
            lines += [None, name, place, "The phone rang twice."]
    book, _ = prepare(
        extract(manuscript(tmp_path / "raw.docx", lines[1:]), language="en")
    )
    assert [n.label for n in book.toc] == ["Detective Davis", "Nobody"] * 2
    assert sum(b.wordRole == "chapter-subtitle" for b in book.blocks()) == 4


@pytest.mark.parametrize(
    "line, found",
    [
        ("Naples, June 1987", True),
        ("14 December 1989", True),
        ("Monday, 6:42 a.m.", True),
        ("Tuesday night", True),
        ("May I come in", False),
        ("Monday came too soon", False),
        ("She was born in June 1987", False),
    ],
)
def test_datelines(line, found):
    assert bool(DATELINE.fullmatch(line)) == found


def test_draft_shows_the_book_in_every_design(tmp_path):
    engine.analyze(manuscript(tmp_path / "raw.docx"), tmp_path)
    html = (tmp_path / "draft.html").read_text(encoding="utf8")
    assert "The rain had not stopped for a week." in html
    assert "“You kept it,”" in html and "<script" not in html
    for design in DESIGNS:
        assert html.count(f'<style data-design="{design}">') == 1
    assert not (tmp_path / "draft.epub").exists()
    info = json.loads((tmp_path / "analysis.json").read_text())
    assert info["templates"] == list(DESIGNS)


def test_designs_share_class_names():
    """One rendition can serve every design only while this holds."""
    folder = Path("backend/templates")
    names = {
        d: class_names(
            (folder / "genre.css").read_text()
            + (folder / d / "stylesheet.css").read_text()
        )
        for d in DESIGNS
    }
    assert len({frozenset(n) for n in names.values()}) == 1
