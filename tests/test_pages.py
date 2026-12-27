"""Title and copyright pages, covers and the previews that show them."""

import json
from io import BytesIO
from zipfile import ZipFile

import pytest
from docx import Document
from docx.enum.text import WD_BREAK
from PIL import Image

from backend import epub, pages
from backend.model import Asset, Metadata
from backend.pdf.source import open_pdf
from backend.word import extract
from backend.word_structure import clean_typing, prepare
from backend.workers import engine

PROSE = "The lamp was still burning when she came home that night."


def novel(path, *front, chapters=2, gap=()):
    """A synthetic manuscript. Chapters listed in gap have blank lines."""
    doc = Document()
    for line in front:
        doc.add_paragraph(line)
    if front:
        doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    for n in range(1, chapters + 1):
        doc.add_heading(f"Chapter {n}", 1)
        for _ in range(6):
            doc.add_paragraph(PROSE)
            if n in gap:
                doc.add_paragraph("")
    doc.save(path)
    return path


def built(tmp_path, book, **options):
    out = tmp_path / "book.epub"
    out.unlink(missing_ok=True)
    before = options.pop("before", None)
    report = {}

    def fake(path, output, *, verify, **_):
        verify(path)
        output.write_bytes(path.read_bytes())
        return report

    from backend import quality

    real, quality.qualify = quality.qualify, fake
    try:
        result = epub.convert(
            book, "fiction-hearth", out, source_metadata=before, **options
        )
    finally:
        quality.qualify = real
    with ZipFile(out) as z:
        return result, {
            n.removeprefix("EPUB/"): z.read(n).decode()
            for n in z.namelist()
            if n.endswith((".xhtml", ".opf"))
        }


def test_missing_pages_are_offered_once(tmp_path):
    book, _ = prepare(extract(novel(tmp_path / "a.docx"), language="en"))
    assert pages.missing(book) == list(pages.CHOICES)
    front = ("The Harbour", "Lee Park", "Copyright © 2026 Lee Park")
    book, _ = prepare(extract(novel(tmp_path / "b.docx", *front), language="en"))
    assert pages.missing(book) == list(pages.CHOICES[2:])


def test_custom_matter_surrounds_source_in_reading_order(tmp_path):
    source = extract(
        novel(tmp_path / "a.docx", "THE HARBOR", "by Lee Park"), language="en"
    )
    before = source.metadata
    source.metadata = Metadata(
        title="Library title", author="Library name", language="en"
    )
    text = {
        "preface": "How it started",
        "dedication": "For Lee",
        "copyright": "Custom notice <2026>",
        "about-the-author": "At home by the sea.",
        "acknowledgments": "Thank you, Alex.\nOne & Two",
    }
    report, files = built(
        tmp_path, source, before=before, pages=list(text), page_text=text
    )
    assert report["addedPages"] == sorted(text)
    assert [n for n in files if n.endswith(".xhtml")][:8] == [
        "title-page.xhtml",
        "copyright.xhtml",
        "dedication.xhtml",
        "preface.xhtml",
        "chapter-1.xhtml",
        "chapter-2.xhtml",
        "acknowledgments.xhtml",
        "about-the-author.xhtml",
    ]
    assert "THE HARBOR" in files["title-page.xhtml"]
    assert "Custom notice &lt;2026&gt;" in files["copyright.xhtml"]
    assert "All rights reserved" not in files["copyright.xhtml"]
    assert "One &amp; Two" in files["acknowledgments.xhtml"]
    assert "Thank you, Alex." in files["acknowledgments.xhtml"]
    assert "For Lee" in files["dedication.xhtml"]
    assert "How it started" in files["preface.xhtml"]
    assert "At home by the sea." in files["about-the-author.xhtml"]


def test_rich_pages_preserve_inline_marks_and_spaces(tmp_path):
    book = extract(novel(tmp_path / "book.docx"), language="en")
    book.metadata = Metadata(title="Harbor", author="Lee", language="en")
    lines = [
        [{"text": "For "}, {"text": "Lee", "marks": ["bold", "italic"]}],
        [
            {"text": "<Jo>", "marks": ["underline"]},
            {"text": " and "},
            {"text": "me", "marks": ["strike"]},
        ],
    ]
    lines = [{"runs": line} for line in lines] + [
        {"kind": "ordered", "runs": [{"text": "First"}]},
        {"kind": "ordered", "runs": [{"text": "Second"}]},
        {"kind": "bullet", "runs": [{"text": "Point"}]},
        {"kind": "rule", "runs": []},
        {
            "kind": "quote",
            "align": "right",
            "runs": [{"text": "Visit", "href": "https://example.org/"}],
        },
    ]
    _, files = built(tmp_path, book, pages=["preface"], page_text={"preface": lines})
    page = files["preface.xhtml"]
    assert page.count("<li>") == 3 and "<ol" in page and "<ul" in page
    assert "<hr" in page and "<blockquote" in page and "page-right" in page
    assert 'href="https://example.org/"' in page
    assert "For " in page and "<strong>" in page and "<em>" in page
    assert "<u>&lt;Jo&gt;</u> and <s>me</s>" in page


def test_format_only_page_edit(tmp_path):
    doc = Document()
    doc.add_heading("Preface", 1)
    doc.add_paragraph().add_run(PROSE).italic = True
    doc.add_heading("Chapter 1", 1)
    doc.add_paragraph(PROSE)
    doc.save(tmp_path / "book.docx")
    book, _ = prepare(extract(tmp_path / "book.docx", language="en"))
    original = pages.existing(book)["preface"]["rich"]
    assert original[0]["runs"][0]["marks"] == ["italic"]
    edited = pages.replace_pages(
        book, {"preface": [{"runs": [{"text": PROSE, "marks": []}]}]}
    )
    assert "rich" not in pages.existing(edited)["preface"]
    assert pages.existing(book)["preface"]["rich"] == original


def test_existing_sections_are_not_offered_again(tmp_path):
    doc = Document()
    for name in ("Preface", "Chapter 1", "Acknowledgements", "About the Author"):
        doc.add_heading(name, 1)
        doc.add_paragraph(PROSE)
    doc.save(tmp_path / "a.docx")
    book, _ = prepare(extract(tmp_path / "a.docx", language="en"))
    assert not set(pages.missing(book)) & {"preface", *pages.BACK}
    original = pages.existing(book)
    for key in ("preface", *pages.BACK):
        assert original[key]["text"] == PROSE
    changed = pages.replace_pages(book, {"preface": "New introduction."})
    assert pages.existing(changed)["preface"]["text"] == "New introduction."
    assert pages.existing(book) == original


def test_replacing_existing_pages_in_place(tmp_path):
    doc = Document()
    for lines in (
        ("THE HARBOR", "by Lee Park"),
        ("Copyright 2019 Lee Park", "All rights reserved."),
        ("For Mia",),
    ):
        for line in lines:
            doc.add_paragraph(line)
        doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    doc.add_heading("Chapter 1", 1)
    doc.add_paragraph(PROSE)
    doc.save(tmp_path / "book.docx")
    book = extract(tmp_path / "book.docx", language="en")
    source = book.metadata
    book.metadata = Metadata(title="Library", author="Lee", language="en")
    edits = {"copyright": "New notice\nSecond line", "dedication": "For Alex"}
    report, files = built(
        tmp_path,
        book,
        before=source,
        pages=list(edits),
        page_text=edits,
        replace_pages=list(edits),
    )
    assert report["addedPages"] == []
    assert report["replacedPages"] == sorted(edits)
    text = "".join(files.values())
    assert text.count("New notice") == text.count("For Alex") == 1
    assert "For Mia" not in text and "All rights reserved." not in text
    assert "THE HARBOR" in text and PROSE in text


def test_added_pages_open_the_book(tmp_path):
    book = extract(novel(tmp_path / "a.docx"), language="en")
    before = book.metadata
    book.metadata = Metadata(
        title="The Harbour",
        author="Lee Park",
        language="en",
        publisher="Quay Press",
        isbn="9780306406157",
    )
    report, files = built(tmp_path, book, before=before, pages=["title", "copyright"])
    assert report["addedPages"] == ["copyright", "title"]
    spine = [n for n in files if n.endswith(".xhtml")]
    assert spine[:3] == ["title-page.xhtml", "copyright.xhtml", "chapter-1.xhtml"]
    assert "The Harbour" in files["title-page.xhtml"]
    assert 'type="titlepage"' in files["title-page.xhtml"]
    for line in ("© ", "Lee Park", "All rights reserved.", "Quay Press", "ISBN 978"):
        assert line in files["copyright.xhtml"]
    # The contents list the book, not the pages around it.
    assert "title-page" not in files["nav.xhtml"].split("landmarks")[0]


def test_a_notice_in_another_language_adds_no_english():
    meta = Metadata(title="Le Port", author="Lee Park", language="fr", publisher="Quai")
    assert pages.legal_lines(meta, 2026) == [
        "Le Port",
        "Copyright © 2026 Lee Park",
        "Quai",
    ]


def test_metadata_edits_preserve_the_original_title_and_byline(tmp_path):
    source = extract(
        novel(tmp_path / "a.docx", "THE HARBOR", "by Lee Park"), language="en"
    )
    found, _ = prepare(source)
    assert found.metadata.title == "THE HARBOR"
    before = source.metadata
    source.metadata = Metadata(title="The Harbour", author="Lee Parker", language="en")
    _, files = built(tmp_path, source, before=before)
    assert "THE HARBOR" in files["title-page.xhtml"]
    assert "by Lee Park</" in files["title-page.xhtml"]
    assert "Lee Parker" not in files["title-page.xhtml"]
    assert "The Harbour" not in files["title-page.xhtml"]
    assert ">The Harbour</dc:title>" in files["content.opf"]
    assert ">Lee Parker</dc:creator>" in files["content.opf"]


def test_metadata_edits_preserve_a_styled_word_byline(tmp_path):
    """The page names the author in Word's Subtitle style, not the file details."""
    doc = Document()
    doc.core_properties.author = "Laptop"
    doc.add_paragraph("The Harbour", style="Title").alignment = 1
    doc.add_paragraph("Lee Park", style="Subtitle").alignment = 1
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    for n in (1, 2):
        doc.add_heading(f"Chapter {n}", 1)
        doc.add_paragraph(PROSE)
    doc.save(tmp_path / "a.docx")
    source = extract(tmp_path / "a.docx", language="en")
    before = source.metadata
    source.metadata = Metadata(title="The Harbour", author="Sam Rivers", language="en")
    _, files = built(tmp_path, source, before=before)
    assert "Sam Rivers" not in files["title-page.xhtml"]
    assert "Lee Park" in files["title-page.xhtml"]


def test_blank_lines_are_judged_chapter_by_chapter(tmp_path):
    """One chapter typed with blank lines must not look unlike the others."""
    path = novel(tmp_path / "a.docx", chapters=4, gap=(3,))
    book, _ = prepare(extract(path, language="en"))
    book = clean_typing(book)
    assert not [
        b.id for b in book.blocks() if not "".join(r.text or "" for r in b.runs).strip()
    ]


def test_a_quotation_credited_on_its_own_line_is_an_epigraph(tmp_path):
    doc = Document()
    for line in ("The Harbour", "Lee Park"):
        doc.add_paragraph(line)
    doc.paragraphs[-1].add_run().add_break(WD_BREAK.PAGE)
    doc.add_paragraph("“Keep the light on”.  - Lee Park -")
    doc.add_heading("Chapter 1", 1)
    doc.add_paragraph(PROSE)
    doc.save(tmp_path / "a.docx")
    book, _ = prepare(extract(tmp_path / "a.docx", language="en"))
    roles = {b.wordRole for b in book.blocks() if "Keep the light" in str(b.runs)}
    assert roles == {"epigraph"}


def picture(color, size=(400, 600)):
    data = BytesIO()
    Image.new("RGB", size, color).save(data, "PNG")
    return data.getvalue()


def test_a_new_cover_takes_the_place_of_the_old_one(tmp_path):
    from hashlib import sha256

    book, _ = prepare(extract(novel(tmp_path / "a.docx"), language="en"))

    def asset(name, data):
        key = sha256(data).hexdigest() + ".png"
        return Asset(
            id=name, sourceRef=name, key=key, mediaType="image/png", width=4, height=6
        )

    old, new = picture("red"), picture("blue")
    first = pages.replace_cover(book, asset("old", old), old)
    assert epub.cover_page(first) and len(first.sections) == len(book.sections)
    second = pages.replace_cover(first, asset("new", new), new)
    assert [a.id for a in second.assets] == ["new"]
    assert second.metadata.coverAssetId == "new"


def test_a_text_pdf_offers_pages_and_a_cover(tmp_path):
    from examples.pdf_samples import canvas

    pdf = canvas(tmp_path / "source.pdf")
    for n in range(1, 4):
        pdf.setFont("Helvetica-Bold", 22)
        pdf.drawString(35, 470, f"Chapter {n}")
        pdf.setFont("Helvetica", 12)
        for row in range(14):
            pdf.drawString(35, 420 - 16 * row, "The tide turned and the bell rang out.")
        pdf.showPage()
    pdf.save()
    with open_pdf(
        tmp_path / "source.pdf", title="T", author="A", language="en"
    ) as opened:
        assert opened
    engine.analyze(tmp_path / "source.pdf", tmp_path)
    info = json.loads((tmp_path / "analysis.json").read_text(encoding="utf8"))
    assert info["cover"] and not info["hasCover"]
    assert info["pages"] == list(pages.CHOICES)
    draft = (tmp_path / "draft.html").read_text(encoding="utf8")
    assert 'data-part="added-title"' in draft
    assert 'data-part="added-copyright"' in draft
    assert 'data-part="added-about-the-author"' in draft
    own = (tmp_path / "draft-own.html").read_text(encoding="utf8")
    assert "added-" not in own and "The tide turned" in own


def test_a_repaired_epub_is_previewed_with_its_own_rules(tmp_path):
    book, _ = prepare(extract(novel(tmp_path / "a.docx"), language="en"))
    book.metadata = Metadata(title="T", author="A", language="en")
    path = tmp_path / "source.epub"
    epub.build(book, "fiction-side-a", path)
    html = engine.preview(path, None)
    assert ".chapter-title" in html or "h1" in html.split("</style>")[0]
    assert "@font-face" not in html and "url(" not in html


def test_own_rules_load_nothing():
    from lxml import etree as ET

    opf = ET.fromstring(
        '<package xmlns="http://www.idpf.org/2007/opf"><manifest>'
        '<item id="s" href="s.css" media-type="text/css"/></manifest></package>'
    )
    css = (
        b'@import "x.css"; /* note */ @font-face { font-family: X; src: url(x.ttf) }'
        b" p { color: red; background: url(http://a.example/x.png); margin: 0 }"
        b" </style><script>"
    )
    rules = engine.own_css({"s.css": css}, opf, "content.opf")
    assert "color: red" in rules and "margin: 0" in rules
    for bad in ("url", "@import", "@font-face", "<", "note"):
        assert bad not in rules


def test_unknown_pages_are_refused():
    with pytest.raises(ValueError, match="Unknown page"):
        pages.add_pages(object(), ["blurb"])
