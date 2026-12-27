"""How a book is recognized: fixed pages or flowing text, formatted or raw."""

import os
from zipfile import ZipFile

import pytest
from docx import Document
from docx.shared import Pt
from lxml import etree as ET
from PIL import Image

from backend.ai.engine import styling
from backend.epub import build, compare
from backend.layouts import (
    Look,
    classify,
    classify_blocks,
    coverage,
    declared_fixed,
    explain,
    is_recipe,
)
from backend.pdf.fixed import bookmarks, build_fixed, verify_fixed
from backend.pdf.source import open_pdf
from backend.quality import validate
from backend.word import extract
from backend.word_structure import prepare
from examples.pdf_samples import canvas

PROSE = "Mara carried the lantern up the narrow stair and counted each step. " * 8


def pages(n, **values):
    return [Look(i + 1, **values) for i in range(n)]


@pytest.mark.parametrize(
    ("looks", "kind", "fixed"),
    [
        # Full-page art with a line of text, as in a picture book or a comic.
        (pages(16, words=12, picture=0.8), "pictures", True),
        (pages(16, words=0, picture=1.0, scanned=30), "pictures", True),
        # Recipes need words, so the pictures and the vocabulary decide.
        (pages(12, words=180, picture=0.4, recipe=True), "cookbook", True),
        (pages(12, words=180, picture=0.0, recipe=True), "text", False),
        # Text set across pictures that could not be put in reading order.
        (pages(10, words=250, picture=0.5, refused=True), "designed", True),
        # A novel, also with a map, some plates, or as a scan of every page.
        (pages(200, words=300, picture=0.0), "text", False),
        (
            pages(1, words=5, picture=1.0) + pages(80, words=300, picture=0.0),
            "text",
            False,
        ),
        (
            pages(8, words=10, picture=0.9) + pages(40, words=300, picture=0.0),
            "text",
            False,
        ),
        (pages(30, words=0, picture=1.0, scanned=320, refused=False), "text", False),
        ([], "text", False),
    ],
)
def test_page_evidence(looks, kind, fixed):
    result = classify(looks)
    assert (result["kind"], result["fixed"]) == (kind, fixed)
    assert bool(explain(result, True)) is fixed


def test_overlapping_pictures_count_once():
    half = (0, 0, 50, 100)
    assert coverage([half, half], 100, 100) == pytest.approx(0.5, abs=0.05)
    assert coverage([], 100, 100) == 0


def test_recipe_words():
    assert is_recipe("Serves 4. Preheat the oven. Add 2 tbsp of oil.")
    assert not is_recipe("She poured two cups of tea and sat by the window.")


def word(path, fill):
    doc = Document()
    doc.core_properties.title = "The Harbour Light"
    doc.core_properties.author = "Mara Lind"
    fill(doc)
    doc.save(path)
    return extract(path, language="en")


def test_word_picture_book(tmp_path):
    Image.new("RGB", (60, 60), "#1f4e5f").save(tmp_path / "art.png")

    def fill(doc):
        for i in range(8):
            doc.add_paragraph(f"Pip looked at star {i}.")
            doc.add_picture(str(tmp_path / "art.png"))

    result = classify_blocks(word(tmp_path / "a.docx", fill))
    assert result["kind"] == "pictures" and result["fixed"]
    assert "PDF" in explain(result, False)
    novel = word(tmp_path / "b.docx", lambda d: d.add_paragraph(PROSE))
    assert not classify_blocks(novel)["fixed"]


OPF = '<package xmlns="http://www.idpf.org/2007/opf"><metadata>{}</metadata><spine>{}</spine></package>'


@pytest.mark.parametrize(
    ("meta", "spine", "files", "fixed"),
    [
        ('<meta property="rendition:layout">pre-paginated</meta>', "", {}, True),
        ('<meta name="fixed-layout" content="true"/>', "", {}, True),
        (
            "",
            '<itemref properties="rendition:layout-pre-paginated"/>' * 2 + "<itemref/>",
            {},
            True,
        ),
        (
            "",
            '<itemref properties="rendition:layout-pre-paginated"/>' + "<itemref/>" * 9,
            {},
            False,
        ),
        (
            "",
            "",
            {
                "META-INF/com.apple.ibooks.display-options.xml": b'<option name="fixed-layout">true</option>'
            },
            True,
        ),
        ('<meta property="rendition:layout">reflowable</meta>', "", {}, False),
    ],
)
def test_declared_layout(meta, spine, files, fixed):
    root = ET.fromstring(OPF.format(meta, spine))
    assert declared_fixed(files, root) is fixed


def typed(doc, title=lambda doc, text: doc.add_paragraph(text)):
    for i, name in enumerate(("The Keeper", "Low Water", "Morning"), 1):
        title(doc, f"Chapter {i}: {name}")
        doc.add_paragraph(PROSE)


def by_hand(doc, text):
    p = doc.add_paragraph()
    p.alignment = 1
    run = p.add_run(text)
    run.bold, run.font.size = True, Pt(20)


@pytest.mark.parametrize(
    ("title", "expected"),
    [
        (lambda doc, text: doc.add_paragraph(text), "raw"),
        (by_hand, "partially_formatted"),
        (lambda doc, text: doc.add_heading(text, 1), "formatted"),
    ],
)
def test_formatting_is_what_the_author_did(tmp_path, title, expected):
    book = word(tmp_path / "a.docx", lambda d: typed(d, title))
    assert styling(book) == expected


def numbered(doc, words=PROSE):
    for i, name in enumerate(("The Keeper", "Low Water", "Morning"), 1):
        doc.add_paragraph(f"{i}. {name}")
        doc.add_paragraph(words)


def test_numbered_titles(tmp_path):
    book = prepare(word(tmp_path / "a.docx", numbered))[0]
    labels = ["1. The Keeper", "2. Low Water", "3. Morning"]
    assert [n.label for n in book.toc][-3:] == labels
    # A list counts up too, but has no prose under each number.
    plain = prepare(word(tmp_path / "b.docx", lambda d: numbered(d, "Buy oil.")))[0]
    assert not set(labels) & {n.label for n in plain.toc}


def test_title_below_a_lone_number(tmp_path):
    def fill(doc):
        for number, name in (("ONE", "The Keeper"), ("TWO", "Low Water")):
            doc.add_paragraph(number)
            doc.add_paragraph(name)
            doc.add_paragraph(PROSE)

    book = prepare(word(tmp_path / "a.docx", fill))[0]
    labels = [n.label for n in book.toc]
    assert labels[-2:] == ["ONE — The Keeper", "TWO — Low Water"]


def test_contents_for_older_readers(tmp_path):
    book = prepare(word(tmp_path / "a.docx", typed))[0]
    dest = tmp_path / "book.epub"
    build(book, "fiction-hearth", dest)
    compare(book, dest, "fiction-hearth")
    with ZipFile(dest) as z:
        ncx = ET.fromstring(z.read("EPUB/toc.ncx"))
        nav = ET.fromstring(z.read("EPUB/nav.xhtml"))
        opf = ET.fromstring(z.read("EPUB/content.opf"))
    contents, landmarks = nav.findall(".//{*}nav")
    assert ncx.xpath("//*[local-name()='navLabel']/*/text()") == [
        a.text for a in contents.iter("{*}a")
    ]
    assert opf.find("{*}spine").get("toc") == "ncx"
    # Every landmark opens a page of the book. The contents list is not one.
    spine = {i.get("idref") + ".xhtml" for i in opf.iter("{*}itemref")}
    links = [a.get("href") for a in landmarks.iter("{*}a")]
    assert links and set(links) <= spine


def picture_book(path, marks=()):
    pdf = canvas(path)
    for i in range(4):
        if i in marks:
            pdf.bookmarkPage(str(i))
            pdf.addOutlineEntry(f"Part {marks.index(i) + 1}", str(i))
        pdf.drawString(35, 60, f"Pip found star number {i + 1}.")
        pdf.showPage()
    pdf.save()


@pytest.mark.parametrize("marks", [(), (0, 2)])
def test_fixed_pages_keep_words_and_bookmarks(tmp_path, marks):
    picture_book(tmp_path / "a.pdf", marks)
    dest = tmp_path / "a.epub"
    with open_pdf(tmp_path / "a.pdf", language="en") as (pdf, _, _, meta):
        contents = bookmarks(pdf)
        assert contents == [(f"Part {n + 1}", p) for n, p in enumerate(marks)]
        frames = build_fixed(pdf, meta, dest)
        verify_fixed(dest, frames, contents)
    with ZipFile(dest) as z:
        page = ET.fromstring(z.read("EPUB/page-3.xhtml"))
        assert page.xpath("string(//*[@class='page-text'])").split() == (
            ["Pip", "found", "star", "number", "3."]
        )
        nav = ET.fromstring(z.read("EPUB/nav.xhtml"))
        first = [a.text for a in nav.find(".//{*}nav").iter("{*}a")]
        assert first == (
            ["Part 1", "Part 2"] if marks else [f"Page {i}" for i in range(1, 5)]
        )
        opf = ET.fromstring(z.read("EPUB/content.opf"))
        covers = opf.xpath("//*[@properties='cover-image']/@href")
        assert covers == ["images/page-1.png"]
    if os.getenv("EPUBCHECK_JAR"):
        report = validate(dest, tmp_path)
        assert report["passed"], report
