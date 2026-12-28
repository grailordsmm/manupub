"""References written from the synthetic manuscript, independent of extraction."""

import json
import os
from zipfile import ZipFile

import pytest
from lxml import etree as ET
from pypdf import PdfReader, PdfWriter
from pypdf.generic import ArrayObject, DictionaryObject, NameObject, NumberObject

from backend import epub
from backend.chapters import apply_outline, outline, text_of
from backend.model import Book
from backend.pdf.reflow import extract_pdf
from examples.pdf_samples import canvas


def read(path, **options):
    return extract_pdf(path, language="en", **options)


def story(path, styled):
    c = canvas(path)
    c.setFont("Helvetica-Bold" if styled else "Helvetica", 21 if styled else 12)
    c.drawCentredString(210, 410, "The Sounding Line")
    c.setFont("Helvetica", 12)
    c.drawCentredString(210, 391, "By BookHiiv Samples")
    c.showPage()
    c.drawCentredString(210, 360, "For my sister")
    c.showPage()
    for number, name in [(1, "The Harbour"), (3, "The Return")]:
        c.setFont("Helvetica-Bold" if styled else "Helvetica", 17 if styled else 12)
        c.drawString(35, 480, f"Chapter {number}")
        c.drawString(35, 460, name)
        c.setFont("Helvetica", 12)
        c.drawString(35, 442, "We left before the sun came up and caught the very")
        c.drawString(35, 427, "first train.")
        c.drawString(35, 412, "The station was deserted when we finally arrived.")
        c.drawString(35, 397, "* * *" if number == 1 else "#")
        c.setFont("Helvetica-Oblique", 12)
        c.drawString(35, 382, "She knew.")
        c.showPage()
    c.drawString(35, 480, "About the Author")
    c.drawString(35, 465, "The author lives beside the river.")
    c.save()


@pytest.mark.parametrize("styled", [False, True])
def test_manuscript(tmp_path, styled):
    path = tmp_path / "story.pdf"
    story(path, styled)
    original = path.read_bytes()
    book, stats = read(path)
    assert [n.label for n in book.toc] == [
        "Title page",
        "Dedication",
        "Chapter 1 The Harbour",
        "Chapter 3 The Return",
        "About the Author",
    ]
    assert [s.role for s in book.sections] == [
        "front",
        "front",
        "chapter",
        "chapter",
        "back",
    ]
    assert [b.wordRole for b in book.sections[0].blocks] == [
        "book-title",
        "author-name",
    ]
    for section in book.sections[:2]:
        for block in section.blocks:
            assert book.styles[block.style].alignment == "center"
    for section, marker in zip(book.sections[2:4], ("* * *", "#"), strict=True):
        assert [b.wordRole for b in section.blocks] == [
            "chapter-title",
            "opening-paragraph",
            "body-paragraph",
            "scene-break",
            "opening-paragraph",
        ]
        assert [text_of(b) for b in section.blocks[1:]] == [
            "We left before the sun came up and caught the very first train.",
            "The station was deserted when we finally arrived.",
            marker,
            "She knew.",
        ]
        assert section.blocks[-1].runs[0].marks == ["italic"]
    assert any(w.code == "chapter_gap" for w in book.warnings)
    assert stats["elementCounts"]["about-the-author"] == 1
    assert Book.restore(book.model_dump_json(), {}).model_dump() == book.model_dump()
    assert path.read_bytes() == original
    mode = "preserve" if styled else "fiction-hearth"
    dest = tmp_path / "story.epub"
    if os.getenv("EPUBCHECK_JAR"):
        report = epub.convert(book, mode, dest)
        assert report["elementCounts"]["scene-break"] == 2
    else:
        epub.build(book, mode, dest)
    epub.compare(book, dest, mode)
    with ZipFile(dest) as archive:
        chapter = ET.fromstring(archive.read("EPUB/chapter-1.xhtml"))
        assert chapter.findtext(".//{*}em") == "She knew."
        assert chapter.xpath("//*[contains(@class,'scene-break')]/text()") == ["* * *"]
        if not styled:
            assert chapter.xpath("//*[contains(@class,'opening-paragraph')]")
        else:
            css = archive.read("EPUB/style.css").decode()
            assert ".dedication {" in css
            assert "text-align: center" in css.split(".dedication {")[1].split("}")[0]


def test_bookmarks_are_page_specific(tmp_path):
    path = tmp_path / "outline.pdf"
    c = canvas(path)
    for i, title in enumerate(["A quiet landing", "The empty boat", "Never printed"]):
        c.bookmarkPage(str(i))
        c.addOutlineEntry(title, str(i))
        c.drawString(35, 480, title if i != 2 else "An unrelated paragraph.")
        c.drawString(35, 465, "She rowed back to the harbour before dawn.")
        c.showPage()
    c.save()
    book, stats = read(path)
    assert [n.label for n in book.toc] == ["A quiet landing", "The empty boat"]
    assert stats["evidence"]["bookmark"] == 2
    assert any(w.code == "pdf_bookmark" for w in book.warnings)
    assert "Never printed" not in book.model_dump_json()


def test_tagged_page(tmp_path):
    path = tmp_path / "tagged.pdf"
    c = canvas(path)
    lines = ["the last watch", "Someone knocked.", "Nobody answered.", "Another voice"]
    tags = ["H1", "P", "P", "H2"]
    for i, line in enumerate(lines):
        c.addLiteral(f"/{tags[i]} <</MCID {i}>> BDC")
        c.drawString(35, 480 - i * 15, line)
        c.addLiteral("EMC")
    c.save()
    writer = PdfWriter(clone_from=PdfReader(path))
    children = ArrayObject()
    for i, tag in enumerate(tags):
        children.append(
            DictionaryObject(
                {
                    NameObject("/S"): NameObject("/" + tag),
                    NameObject("/Pg"): writer.pages[0].indirect_reference,
                    NameObject("/K"): NumberObject(i),
                }
            )
        )
    writer.root_object[NameObject("/StructTreeRoot")] = DictionaryObject(
        {NameObject("/K"): children}
    )
    writer.write(path)
    book, stats = read(path)
    assert [text_of(b) for b in book.blocks()] == lines
    assert [b.level for b in book.blocks()] == [1, None, None, 2]
    assert [n.label for n in book.toc] == [lines[0]]
    assert stats["evidence"]["tag"] == 4


def test_contents_and_review(tmp_path):
    path = tmp_path / "printed.pdf"
    c = canvas(path)
    for i, label in enumerate(
        ["Contents", "low tide .... 2", "High water .... 3", "Missing .... 4"]
    ):
        c.drawString(35, 480 - 15 * i, label)
    c.showPage()
    for title in ["low tide", "High water"]:
        c.drawString(35, 480, title)
        c.drawString(35, 465, "They had come down from the hills that morning.")
        c.showPage()
    c.save()
    book, stats = read(path)
    assert [b.wordRole for b in book.sections[0].blocks[:4]] == ["contents-title"] + [
        "toc-entry"
    ] * 3
    assert any(w.code == "contents_missing" for w in book.warnings)
    rows = outline(book, stats["chapterReview"])
    assert [(r["label"], r["detected"]) for r in rows] == [
        ("low tide", False),
        ("High water", False),
    ]
    assert all("contents" in row["reviewReason"] for row in rows)
    changed = apply_outline(book, {rows[0]["id"]: True})
    assert changed.sections[1].blocks[0].wordRole == "chapter-title"
    assert changed.sections[1].blocks[1].wordRole == "opening-paragraph"
    assert len(book.sections) == 1
    assert [text_of(b) for b in changed.blocks()] == [text_of(b) for b in book.blocks()]


def test_verse_and_false_chapters(tmp_path):
    path = tmp_path / "verse.pdf"
    c = canvas(path)
    c.drawString(35, 490, "Chapter One")
    c.drawString(35, 465, "Chapter two was the only part she remembered.")
    for i, line in enumerate(
        [
            "A voice in the dark",
            "wind in the fields",
            "and a pale moon",
            "above the trees",
        ]
    ):
        c.drawString(65, 420 - 15 * i, line)
    c.showPage()
    c.drawString(35, 480, "the last line belongs on a new page.")
    c.save()
    book, _ = read(path)
    assert len(book.sections) == 1
    verse = next(b for b in book.blocks() if b.type == "verse")
    assert sum(bool(r.br) for r in verse.runs) == 3
    assert text_of(list(book.blocks())[-1]) == "the last line belongs on a new page."


def test_double_spaced_manuscript(tmp_path):
    path = tmp_path / "draft.pdf"
    c = canvas(path)
    lines = [
        "The heavy wooden chest had always been more trouble",
        "than it was worth, especially when the family had to",
        "move it to another house in the middle of the city.",
        "Nobody had looked inside since the last summer we",
        "spent together at the lake. The key was in the attic.",
    ]
    for i, line in enumerate(lines):
        c.drawString(50 if i == 3 else 35, 480 - i * 24, line)
    c.save()
    book, _ = read(path)
    assert [text_of(b) for b in book.blocks()] == [
        " ".join(lines[:3]),
        " ".join(lines[3:]),
    ]


def test_uncertain_compounds(tmp_path):
    path = tmp_path / "compound.pdf"
    c = canvas(path)
    c.drawString(35, 480, "A new zorf-")
    c.drawString(35, 465, "mixel at the edge of the harbour.")
    c.save()
    book, stats = read(path)
    assert "zorf-mixel" in text_of(next(book.blocks()))
    assert stats["uncertainHyphens"] == [1]
    assert any(w.code == "pdf_hyphen" for w in book.warnings)


@pytest.mark.parametrize("titles", [["One", "Two"], ["River Road", "Deep Waters"]])
def test_plain_page_openings(tmp_path, titles):
    path = tmp_path / "headings.pdf"
    c = canvas(path)
    for i, title in enumerate(titles):
        c.drawString(35, 535, str(i + 1))
        c.drawString(35, 480, title)
        c.drawString(35, 465, "By the time we reached the lake the boat had gone.")
        c.showPage()
    c.save()
    book, stats = read(path, remove_running=True)
    rows = outline(book, stats["chapterReview"])
    assert [r["label"] for r in rows] == titles
    assert all(r["detected"] == (titles[0] == "One") for r in rows)
    assert len(list(book.blocks())) == 4


def test_tagged_paragraph_is_not_a_chapter(tmp_path):
    path = tmp_path / "conflict.pdf"
    c = canvas(path)
    for i, name in enumerate(["The Wind", "The Rain"]):
        c.bookmarkPage(str(i))
        c.addOutlineEntry(name, str(i))
        c.addLiteral("/P <</MCID 0>> BDC")
        c.drawString(35, 480, name)
        c.addLiteral("EMC")
        c.drawString(35, 460, "Some other line.")
        c.showPage()
    c.save()
    writer = PdfWriter(clone_from=PdfReader(path))
    children = ArrayObject(
        DictionaryObject(
            {
                NameObject("/S"): NameObject("/P"),
                NameObject("/Pg"): page.indirect_reference,
                NameObject("/K"): NumberObject(0),
            }
        )
        for page in writer.pages
    )
    writer.root_object[NameObject("/StructTreeRoot")] = DictionaryObject(
        {NameObject("/K"): children}
    )
    writer.write(path)
    book, stats = read(path)
    assert stats["evidence"] == {"tag": 2}
    assert not any(b.level for b in book.blocks())
    assert any(w.code == "pdf_bookmark" for w in book.warnings)


def test_repeated_prose_and_cross_page_indent(tmp_path):
    path = tmp_path / "repetition.pdf"
    c = canvas(path)
    sentence = "This was the long walk home through the quiet city."
    c.drawString(35, 480, sentence)
    c.drawString(35, 450, sentence)
    c.drawString(35, 420, "We stayed until nightfall and later")
    c.showPage()
    c.drawString(55, 480, "they walked back along the river to find the hidden")
    c.drawString(35, 465, "boat by the bridge.")
    c.save()
    book, stats = read(path)
    assert [text_of(b) for b in book.blocks()][:2] == [sentence, sentence]
    assert stats["joinedPages"] == 0
    assert {"pdf_repeated_text", "pdf_paragraph"} <= {w.code for w in book.warnings}


def test_overprinted_layer_and_repeated_lines(tmp_path, monkeypatch):
    from dataclasses import replace

    from backend.pdf import reflow

    path = tmp_path / "paint.pdf"
    c = canvas(path)
    for _ in range(3):
        c.drawString(35, 535, "Still here")
        c.showPage()
    c.save()
    native = reflow.native

    def twice(*args):
        words = native(*args)
        return words + [replace(w) for w in words]

    monkeypatch.setattr(reflow, "native", twice)
    book, stats = read(path, remove_running=True)
    assert stats["overprintedWords"] == 6
    assert stats["running"]["pages"] == 0
    assert [text_of(b) for b in book.blocks()] == ["Still here"] * 3


def test_missing_native_cell_preserves_just_that_page(tmp_path, monkeypatch):
    from backend.pdf import reflow

    path = tmp_path / "cell.pdf"
    c = canvas(path)
    for label in ("First", "Second", "Third"):
        c.drawString(35, 420, label + " text.")
        c.showPage()
    c.save()
    lines = reflow.lines

    def lose_word(words, page):
        return lines(words[:-1] if page == 2 else words, page)

    monkeypatch.setattr(reflow, "lines", lose_word)
    book, stats = read(path)
    assert stats["imagePages"] == [2]
    assert [text_of(b) for b in book.blocks()] == ["First text.", "", "Third text."]
    assert list(book.blocks())[1].assetId == book.assets[0].id


@pytest.mark.parametrize("fault", ["missing", "emphasis", "link", "picture", "order"])
def test_reconstruction_guard(tmp_path, monkeypatch, fault):
    from backend.pdf import reflow

    path = tmp_path / "guard.pdf"
    c = canvas(path)
    c.setFont("Helvetica-Oblique", 12)
    c.drawString(35, 480, "See the old lighthouse.")
    c.linkURL("https://example.org", (35, 476, 200, 494))
    c.line(45, 340, 170, 340)
    c.drawString(35, 380, "A different passage.")
    c.save()
    original = reflow.analyze

    def changed(book, *args):
        original(book, *args)
        blocks = book.sections[0].blocks
        if fault == "missing":
            del blocks[1]
        elif fault == "emphasis":
            blocks[0].runs[0].marks = []
        elif fault == "link":
            assert blocks[0].runs[0].href
            blocks[0].runs[0].href = None
        elif fault == "picture":
            assert blocks[-1].assetId
            blocks[0], blocks[-1] = blocks[-1], blocks[0]
        else:
            blocks.reverse()

    monkeypatch.setattr(reflow, "analyze", changed)
    original_bytes = path.read_bytes()
    book, stats = read(path)
    assert stats["recovery"] == "source_blocks"
    assert any(w.code == "pdf_rebuilt" for w in book.warnings)
    blocks = list(book.blocks())
    assert [text_of(b) for b in blocks] == [
        "See the old lighthouse.",
        "A different passage.",
        "",
    ]
    assert blocks[0].runs[0].href == "https://example.org/"
    assert blocks[0].runs[0].marks == ["italic"]
    assert blocks[-1].assetId == book.assets[0].id
    assert path.read_bytes() == original_bytes
    target = tmp_path / "recovered.epub"
    if fault == "missing" and os.getenv("EPUBCHECK_JAR"):
        assert epub.convert(book, "fiction-hearth", target)["epubcheck"] == "passed"
    else:
        epub.build(book, "fiction-hearth", target)
    epub.compare(book, target, "fiction-hearth")


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="Java integration")
def test_verified_worker_recovery(tmp_path, monkeypatch):
    from backend.workers import engine

    path = tmp_path / "source.pdf"
    c = canvas(path)
    for title in ("First", "Second"):
        c.drawString(35, 420, title + " passage.")
        c.showPage()
    c.save()
    baseline, work = tmp_path / "baseline", tmp_path / "work"
    baseline.mkdir()
    work.mkdir()
    engine.analyze(path, baseline)
    events = []
    monkeypatch.setattr(engine, "send", events.append)

    def fail_compare(*args):
        raise ValueError("Content mismatch")

    monkeypatch.setattr(epub, "compare", fail_compare)
    job = {
        "config": {
            "mode": engine.TEMPLATE,
            "autoRepair": True,
            "metadata": {"title": "New title", "author": "Author", "language": "en"},
            "decisions": [],
            "coverId": None,
            "template": "fiction-hearth",
        },
        "format": "pdf",
        "revision": 1,
        "baseline": baseline.name,
        "modelHash": engine.digest((baseline / "book.json").read_bytes()),
    }
    engine.convert(path, work, job)
    assert events == [
        "generating",
        "validating_epub",
        "repairing",
        "validating_epub",
        "quality_checking",
    ]
    report = json.loads((work / "report.json").read_bytes())
    assert report["layout"] == "fixed" and report["epubcheck"] == "passed"
    assert report["recovery"]["reason"] == "content_check"
    assert report["warnings"][0]["code"] == "pdf_fixed_recovery"
    assert report["options"]["mode"] == engine.FIXED
    assert report["requestedOptions"]["mode"] == engine.TEMPLATE
    assert (work / "preview.html").read_text(encoding="utf8").count("<img ") == 2
    with ZipFile(work / "book.epub") as z:
        assert b"New title" in z.read("EPUB/content.opf")
        assert b"First passage" in z.read("EPUB/page-1.xhtml")
        assert b"Second passage" in z.read("EPUB/page-2.xhtml")


def test_failed_recovery_never_publishes(tmp_path, monkeypatch):
    from backend import quality
    from backend.pdf import fixed
    from backend.pdf.conversion import publish
    from backend.reasons import Refusal

    path = tmp_path / "source.pdf"
    c = canvas(path)
    c.drawString(35, 420, "A page with words.")
    c.save()
    book, _ = read(path)
    output = tmp_path / "book.epub"
    monkeypatch.setattr(quality, "validate", lambda *args: {"passed": True})

    def fail(*args):
        raise ValueError("Comparison failed")

    monkeypatch.setattr(epub, "compare", fail)
    monkeypatch.setattr(fixed, "verify_fixed", fail)
    with pytest.raises(Refusal, match="Comparison failed"):
        publish(path, book, "fiction-hearth", output, auto=False)
    with pytest.raises(ValueError, match="Comparison failed") as caught:
        publish(path, book, "fiction-hearth", output)
    assert not isinstance(caught.value, Refusal)
    assert not output.exists()
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="Changed source PDF"):
        publish(path, book, "fiction-hearth", output)
    assert not output.exists()


def test_epubcheck_uses_one_new_edition(tmp_path, monkeypatch):
    from backend import quality
    from backend.pdf.conversion import publish

    path = tmp_path / "source.pdf"
    c = canvas(path)
    c.drawString(35, 420, "A page with words.")
    c.save()
    book, _ = read(path)
    output = tmp_path / "book.epub"
    events = []
    results = iter([False, True])
    monkeypatch.setattr(quality, "validate", lambda *args: {"passed": next(results)})
    monkeypatch.setattr(quality, "repair", lambda *args: [])
    report = publish(path, book, "fiction-hearth", output, stage=events.append)
    assert report["recovery"]["reason"] == "epubcheck"
    assert events == [
        "validating_epub",
        "repairing",
        "validating_epub",
        "quality_checking",
    ]
    assert report["layout"] == "fixed" and output.exists()


def test_numbering_gap_recovers_only_a_printed_heading(tmp_path):
    path = tmp_path / "skipped.pdf"
    c = canvas(path)
    for name in ["Chapter 1", "Two", "Chapter 3", "Chapter 5"]:
        c.drawString(35, 470, name)
        c.drawString(35, 440, "The lamps were already burning along the pier.")
        c.showPage()
    c.save()
    book, stats = read(path)
    assert [n.label for n in book.toc] == ["Chapter 1", "Two", "Chapter 3", "Chapter 5"]
    assert stats["evidence"]["numberGap"] == 1
    assert len([f for f in stats["pdfFindings"] if f["code"] == "chapter_gap"]) == 1
    assert (
        next(f for f in stats["pdfFindings"] if f["code"] == "chapter_gap")["count"]
        == 1
    )
    assert all("Chapter 4" not in text_of(b) for b in book.blocks())


def test_complete_contents_recovers_plain_starts(tmp_path):
    path = tmp_path / "contents.pdf"
    c = canvas(path)
    titles = ["low tide", "a new dawn"]
    c.drawString(35, 460, "Contents")
    for i, name in enumerate(titles):
        c.drawString(35, 430 - 18 * i, f"{name} .... {i + 2}")
    c.showPage()
    for name in titles:
        c.drawString(35, 460, name)
        c.drawString(35, 445, "Another wave broke as they left the beach.")
        c.showPage()
    c.save()
    book, stats = read(path)
    assert [n.label for n in book.toc] == ["Contents", *titles]
    assert stats["evidence"]["orderedContents"] == 2
    assert not stats["chapterReview"]
