"""Small independently specified input and output checks."""

import pytest
from docx import Document
from PIL import Image, ImageDraw
from reportlab.lib.utils import ImageReader

from backend.chapters import preserve_structure
from backend.epub import build, compare
from backend.pdf.reflow import extract_pdf
from backend.word import extract
from backend.word_patterns import ordered_core
from backend.word_structure import prepare
from examples.pdf_samples import canvas


@pytest.mark.parametrize("style", ["bold", "Heading 2", "Normal"])
def test_outline_agreement(tmp_path, style):
    d = Document()
    titles = ["The Old House", "A New Beginning", "The Long Road"]
    for title in titles:
        if style == "bold":
            d.add_paragraph(title).runs[0].bold = True
        else:
            d.add_paragraph(title, style)
        d.add_paragraph(
            "We took the train to town that morning and watched the trees pass by."
        )
        d.add_paragraph("Nobody knew why we had to go.")
    path = tmp_path / "source.docx"
    d.save(path)
    b = extract(path, language="en", title="Trip", author="Jo")
    t, _ = prepare(b)
    kept = preserve_structure(b, t)
    for model in (kept, t):
        assert [n.label for n in model.toc] == titles
        assert [s.role for s in model.sections] == ["chapter"] * 3
    assert [r for x in b.blocks() for r in x.runs] == [
        r for x in kept.blocks() for r in x.runs
    ]


def test_unambiguous_sequence():
    assert ordered_core([2, 1]) == set()
    assert ordered_core([1, 4, 5, 6, 2]) == {1, 4, 5, 6}


def test_header_cannot_eat_chapter(tmp_path):
    path = tmp_path / "running.pdf"
    c = canvas(path)
    for i in range(5):
        c.drawString(30, 535, "The Long Road" if i < 4 else "Chapter 2")
        c.drawString(30, 450, "We looked out of the window as the train moved.")
        c.showPage()
    c.save()
    b, _ = extract_pdf(path, language="en", remove_running=True)
    assert any(n.label == "Chapter 2" for n in b.toc)
    assert b.source.inventory["removedMargins"] == 4


def test_chart_retained(tmp_path, monkeypatch):
    from backend.pdf.layout import Word

    monkeypatch.setattr(
        "backend.pdf.reflow.recognize",
        lambda *args: [Word("Harvest", 38, 200, 140, 220, 20, confidence=98)],
    )
    path = tmp_path / "chart.pdf"
    c = canvas(path)
    c.drawString(35, 480, "The chart shows the changing harvest.")
    im = Image.new("RGB", (600, 400), "white")
    draw = ImageDraw.Draw(im)
    draw.text((10, 10), "Harvest", fill="black")
    draw.rectangle((100, 150, 210, 380), fill="blue")
    c.drawImage(ImageReader(im), 35, 160, 300, 200)
    c.save()
    b, _ = extract_pdf(path, language="en")
    assert len(b.assets) == 1
    for mode in ("preserve", "fiction-hearth"):
        output = tmp_path / (mode + ".epub")
        build(b, mode, output)
        compare(b, output, mode)


def test_numeric_table(tmp_path):
    path = tmp_path / "numbers.pdf"
    c = canvas(path)
    for i in range(5):
        c.drawString(35, 440 - 20 * i, "Port " + str(i))
        c.drawString(260, 440 - 20 * i, str(i * 20))
    c.save()
    b, _ = extract_pdf(path, language="en")
    assert len(next(b for b in b.blocks() if b.type == "table").rows) == 5


def test_small_print_reference(tmp_path):
    path = tmp_path / "reference.pdf"
    c = canvas(path)
    c.setFont("Helvetica", 12)
    c.drawString(35, 460, "The passage [1] was written in the early spring.")
    c.drawString(35, 440, "Several weeks later the river had dried up.")
    c.setFont("Helvetica", 8)
    c.drawString(35, 80, "[1] Reprinted from the first edition.")
    c.save()
    b, stats = extract_pdf(path, language="en")
    assert stats["linkedNotes"] == 1
    note = next(x for x in b.blocks() if x.type == "note")
    assert any(r.noteId == note.id for x in b.blocks() for r in x.runs)
    output = tmp_path / "linked.epub"
    build(b, "preserve", output)
    compare(b, output, "preserve")


def test_nested_bookmark_hierarchy(tmp_path):
    from zipfile import ZipFile

    from lxml import etree as ET

    from backend.pdf.fixed import build_fixed, verify_fixed
    from backend.pdf.source import open_pdf

    path = tmp_path / "parts.pdf"
    c = canvas(path)
    for n, name in enumerate(("Part One", "The Ship", "The Storm")):
        c.bookmarkPage(str(n))
        c.addOutlineEntry(name, str(n), level=int(n > 0))
        c.drawString(35, 450, name)
        c.showPage()
    c.save()
    output = tmp_path / "parts.epub"
    with open_pdf(path, title="Sail", author="A", language="en") as (pdf, _, _, meta):
        frames = build_fixed(pdf, meta, output)
    verify_fixed(output, frames, [("Part One", 0), ("The Ship", 1), ("The Storm", 2)])
    with ZipFile(output) as z:
        nav = ET.fromstring(z.read("EPUB/nav.xhtml"))
        assert len(nav.findall(".//{*}li/{*}ol/{*}li")) == 2


def test_three_columns():
    from backend.pdf.layout import Line, Word, reading_order

    content = [
        Line(
            1,
            [
                Word(str(j), x + k * 20, y, x + k * 20 + 14, y + 10, 10)
                for k in range(4)
            ],
        )
        for y in (40, 55, 70, 85)
        for j, x in enumerate((20, 165, 310))
    ]
    ordered = reading_order(content, 420)
    assert [l.column for l in ordered] == [1] * 4 + [2] * 4 + [3] * 4


def test_doc_notes_normalized(tmp_path, monkeypatch):
    from lxml import etree as ET

    from backend import word

    source = ET.fromstring(
        b'<document><p align="0" indent="0" before="0" after="0" left="0" right="0"><run size="24">Story</run><note kind="footnote" id="1">Publication note</note></p></document>'
    )
    monkeypatch.setattr(word, "read_doc", lambda *_: source)
    doc, _, _ = word.normalize(tmp_path / "legacy.doc", tmp_path)
    book = extract(doc, language="en")
    assert any(
        b.type == "note" and b.runs[0].text == "Publication note" for b in book.blocks()
    )


def test_native_number_restart(tmp_path):
    from docx.oxml import OxmlElement
    from docx.oxml.ns import qn

    d = Document()
    numbering = d.part.numbering_part.element
    inst = numbering.xpath('./w:num[@w:numId="5"]')[0]
    override = OxmlElement("w:lvlOverride")
    override.set(qn("w:ilvl"), "0")
    start = OxmlElement("w:startOverride")
    start.set(qn("w:val"), "7")
    override.append(start)
    inst.append(override)
    for name in ("First", "Second"):
        h = d.add_heading(name, 1)
        h._p.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = 5
        d.add_paragraph("We waited until the fog lifted.")
    path = tmp_path / "start.docx"
    d.save(path)
    b = extract(path, language="en")
    assert [n.label for n in b.toc] == ["7. First", "8. Second"]
    assert b.source.inventory["numberedHeadings"] == 2


def numbered(document, levels):
    """Add one multilevel definition and return a function that adds instances."""
    from docx.oxml import parse_xml
    from docx.oxml.ns import nsdecls

    root = document.part.numbering_part.element
    parts = "".join(
        f'<w:lvl w:ilvl="{i}"><w:start w:val="1"/><w:numFmt w:val="{fmt}"/>'
        + (f'<w:pStyle w:val="{style}"/>' if style else "")
        + f'<w:lvlText w:val="{mask}"/></w:lvl>'
        for i, (fmt, mask, style) in enumerate(levels)
    )
    root.insert(
        0,
        parse_xml(
            f'<w:abstractNum {nsdecls("w")} w:abstractNumId="77">{parts}</w:abstractNum>'
        ),
    )

    def instance(ident, start=None):
        restart = (
            f'<w:lvlOverride w:ilvl="0"><w:startOverride w:val="{start}"/></w:lvlOverride>'
            if start
            else ""
        )
        root.append(
            parse_xml(
                f'<w:num {nsdecls("w")} w:numId="{ident}">'
                f'<w:abstractNumId w:val="77"/>{restart}</w:num>'
            )
        )

    return instance


def use(element, ident):
    element.get_or_add_pPr().get_or_add_numPr().get_or_add_numId().val = ident


PROSE = "We waited until the fog lifted and then walked down to the harbour."


def test_levels_linked_to_heading_styles(tmp_path):
    d = Document()
    numbered(
        d,
        [
            ("upperRoman", "Chapter %1:", "Heading1"),
            ("decimal", "%1.%2", "Heading2"),
        ],
    )(80)
    for name in ("Heading 1", "Heading 2"):
        use(d.styles[name].element, 80)
    for title in ("Dawn", "Dusk"):
        d.add_heading(title, 1)
        d.add_paragraph(PROSE)
        for sub in ("Early ", "Late "):
            d.add_heading(sub + title, 2)
            d.add_paragraph(PROSE)
    path = tmp_path / "linked.docx"
    d.save(path)
    b = extract(path, language="en")
    assert [n.label for n in b.toc] == ["Chapter I: Dawn", "Chapter II: Dusk"]
    headings = ["".join(r.text for r in x.runs) for x in b.blocks() if x.level == 2]
    assert headings == [
        "I.1 Early Dawn",
        "I.2 Late Dawn",
        "II.1 Early Dusk",
        "II.2 Late Dusk",
    ]


def test_instances_share_counters_until_restarted(tmp_path):
    d = Document()
    instance = numbered(d, [("decimal", "%1.", None)])
    instance(80)
    instance(81)
    instance(82, start=1)
    for ident, title in ((80, "A"), (81, "B"), (80, "C"), (82, "D"), (82, "E")):
        use(d.add_heading(title, 1)._p, ident)
        d.add_paragraph(PROSE)
    path = tmp_path / "shared.docx"
    d.save(path)
    assert [n.label for n in extract(path, language="en").toc] == [
        "1. A",
        "2. B",
        "3. C",
        "1. D",
        "2. E",
    ]


def test_heading_that_is_only_a_generated_label(tmp_path):
    d = Document()
    numbered(d, [("cardinalText", "Chapter %1", "Heading1")])(80)
    use(d.styles["Heading 1"].element, 80)
    for _ in range(3):
        d.add_heading("", 1)
        d.add_paragraph(PROSE)
    path = tmp_path / "label.docx"
    d.save(path)
    b = extract(path, language="en", title="T", author="A")
    names = ["Chapter One", "Chapter Two", "Chapter Three"]
    assert [n.label for n in b.toc] == names
    output = tmp_path / "label.epub"
    build(b, "preserve", output)
    compare(b, output, "preserve")


@pytest.mark.parametrize("opening", ["My Great Book", "Chapter 1"])
def test_single_title_above_repeated_headings(tmp_path, opening):
    d = Document()
    d.add_heading(opening, 1)
    titles = ["The Boat", "The Rain", "The Road"]
    for title in titles:
        d.add_heading(title, 2)
        d.add_paragraph(PROSE)
        d.add_paragraph(PROSE)
    path = tmp_path / "title.docx"
    d.save(path)
    b = extract(path, language="en", title="My Great Book", author="A")
    t, _ = prepare(b)
    chapters = [s for s in t.sections if s.role == "chapter"]
    if opening == "Chapter 1":
        assert len(chapters) == 1
    else:
        assert [n.label for n in t.toc][-3:] == titles and len(chapters) == 3


LINES = [
    "The boat left the harbour before the sun was up.",
    "Nobody on the quay had expected it to go early.",
    "My sister counted the crates while I held a lamp.",
    "We had packed bread, two blankets and a map.",
    "By noon the coast was only a thin grey line.",
]


def scan(tmp_path, change=None, turn=0):
    """A photographed page of prose, at three pixels per point."""
    import io

    from PIL import ImageFont
    from reportlab.pdfgen.canvas import Canvas

    image = Image.new("RGB", (1260, 1800), "white")
    draw = ImageDraw.Draw(image)
    font = ImageFont.load_default(38)
    for i, line in enumerate(LINES):
        draw.text((130, 200 + i * 70), line, font=font, fill=(25, 25, 25))
    if change:
        change(draw)
    image = image.rotate(turn, expand=True, fillcolor="white")
    data = io.BytesIO()
    image.save(data, "PNG")
    path = tmp_path / "scan.pdf"
    size = image.width / 3, image.height / 3
    c = Canvas(str(path), pagesize=size)
    c.drawImage(ImageReader(data), 0, 0, *size)
    c.save()
    b, _ = extract_pdf(path, language="en", title="T", author="A")
    text = " ".join(r.text or "" for x in b.blocks() for r in x.runs)
    return b, text


def holds(text, lines):
    """Every line survives. Allow one misread letter, never a missing word."""
    from difflib import SequenceMatcher

    text = "".join(text.split())
    for line in lines:
        line = "".join(line.split())
        found = SequenceMatcher(None, text, line, autojunk=False).get_matching_blocks()
        if sum(m.size for m in found) < len(line) - 1:
            return False
    return True


@pytest.mark.parametrize(
    "change",
    [
        lambda d: d.rectangle((0, 0, 28, 1800), fill=(40, 40, 40)),
        lambda d: d.line((150, 900, 1100, 900), fill="black", width=4),
    ],
    ids=["edge shadow", "printed rule"],
)
def test_scan_marks_do_not_replace_text(tmp_path, change):
    b, text = scan(tmp_path, change)
    assert not b.assets
    assert holds(text, LINES)


def test_scan_separates_a_drawing_from_prose(tmp_path):
    def chart(d):
        for i in range(3):
            d.rectangle(
                (200 + i * 200, 1650 - i * 150, 320 + i * 200, 1700), fill=(30, 60, 160)
            )

    b, text = scan(tmp_path, chart)
    assert len(b.assets) == 1
    assert b.assets[0].height < 700
    assert holds(text, LINES)


@pytest.mark.parametrize("turn", [90, 180, 270])
def test_scan_orientation(tmp_path, turn):
    b, text = scan(tmp_path, turn=turn)
    assert not b.assets
    assert holds(text, LINES)


def manuscript(tmp_path, parts, name="book.docx"):
    d = Document()
    for part in parts:
        d.add_paragraph(part)
    path = tmp_path / name
    d.save(path)
    return path


@pytest.mark.parametrize(
    "titles",
    [
        ["Summer, 1998", "Three Years Earlier", "Winter 2001", "The Next Morning"],
        ["Sarah", "Tom", "Sarah", "Tom"],
        ["before everything changed", "the long way down", "what we kept"],
    ],
    ids=["times", "narrators", "lowercase"],
)
def test_repeated_literary_openings(tmp_path, titles):
    parts = []
    for title in titles:
        parts += ["", title, PROSE, PROSE]
    b = extract(manuscript(tmp_path, parts), language="en", title="T", author="A")
    rows = []
    t, _ = prepare(b, rows=rows)
    assert [n.label for n in t.toc if n.label != "T"] == titles
    assert all(r["confidence"] != "high" for r in rows if r["role"] == "chapter-title")


def test_short_prose_is_not_a_literary_opening(tmp_path):
    parts = []
    for line in ("Sarah laughed.", "Now what?", "I waited, then", "and so on"):
        parts += [PROSE, line, PROSE]
    b = extract(manuscript(tmp_path, parts), language="en", title="T", author="A")
    t, _ = prepare(b)
    assert not [s for s in t.sections if s.role == "chapter"]


def test_pasted_lines_become_paragraphs(tmp_path):
    from backend.word_structure import clean_typing

    wrapped = [
        "The morning sun rose over the mountains and lit the",
        "valley below while the last of the night fog drifted",
        "along the river and into the empty streets of the old",
        "town that had been our home for eleven years.",
    ]
    path = manuscript(tmp_path, ["Chapter 1", *(wrapped * 4)])
    b = extract(path, language="en", title="T", author="A")
    t = clean_typing(prepare(b)[0])
    prose = [
        x for x in t.blocks() if x.wordRole in ("opening-paragraph", "body-paragraph")
    ]
    assert ["".join(r.text for r in x.runs) for x in prose] == [" ".join(wrapped)] * 4
    assert any(w.code == "lines_joined" for w in t.warnings)
    # Ordinary paragraphs keep their breaks.
    path = manuscript(tmp_path, ["Chapter 1", *([PROSE] * 12)], "plain.docx")
    b = extract(path, language="en", title="T", author="A")
    t = prepare(b)[0]
    assert len(list(clean_typing(t).blocks())) == len(list(t.blocks()))


def test_original_file_is_compared_with_the_epub(tmp_path):
    from docx.oxml import OxmlElement

    from backend.source_check import fidelity

    d = Document()
    d.add_heading("Chapter 1", 1)
    for i in range(4):
        d.add_paragraph(f"{i} {PROSE}")
    secret = d.add_paragraph("Visible part. ").add_run("Never shown.")
    secret.font.hidden = True
    p = d.add_paragraph("Kept. ")._p
    gone = OxmlElement("w:del")
    gone.append(d.add_paragraph("Struck out words.").runs[0]._r)
    p.append(gone)
    path = tmp_path / "source.docx"
    d.save(path)
    b = extract(path, language="en", title="T", author="A")
    good = tmp_path / "good.epub"
    build(b, "preserve", good)
    assert fidelity(path, b, good)["status"] == "match"
    # The model itself lost a paragraph, so the older comparison still passes.
    lost = b.model_copy(deep=True)
    lost._files = dict(b._files)
    del lost.sections[0].blocks[2]
    bad = tmp_path / "bad.epub"
    build(lost, "preserve", bad)
    compare(lost, bad, "preserve")
    result = fidelity(path, lost, bad)
    assert result["status"] == "review" and result["missing"] == 1
    # A repeated paragraph is reported as well.
    twice = b.model_copy(deep=True)
    twice._files = dict(b._files)
    copy = twice.sections[0].blocks[2].model_copy(update={"id": "again"})
    twice.sections[0].blocks.append(copy)
    double = tmp_path / "double.epub"
    build(twice, "preserve", double)
    assert fidelity(path, twice, double)["status"] == "review"


def test_original_pdf_is_compared_with_the_epub(tmp_path):
    from backend.source_check import fidelity

    path = tmp_path / "source.pdf"
    c = canvas(path)
    for i in range(3):
        c.drawString(35, 480, f"Page {i} opens with a quiet sentence.")
        c.drawString(35, 440, "Then the second paragraph follows it.")
        c.showPage()
    c.save()
    b, _ = extract_pdf(path, language="en")
    good = tmp_path / "good.epub"
    build(b, "preserve", good)
    assert fidelity(path, b, good)["status"] == "match"
    lost = b.model_copy(deep=True)
    lost._files = dict(b._files)
    block = next(x for x in lost.blocks() if "Page 1" in (x.runs[0].text or ""))
    block.runs[0].text = "Nothing."
    bad = tmp_path / "bad.epub"
    build(lost, "preserve", bad)
    result = fidelity(path, lost, bad)
    assert result["status"] == "review" and result["locations"] == ["page 2"]


LINE = "The river had risen in the night and the lower road was gone."


def drawn(tmp_path, draw):
    path = tmp_path / "drawn.pdf"
    c = canvas(path)
    c.setFont("Helvetica", 12)
    draw(c)
    c.save()
    b, stats = extract_pdf(path, language="en", title="T", author="A")
    output = tmp_path / "drawn.epub"
    build(b, "preserve", output)
    compare(b, output, "preserve")
    return b, stats


def prose(c, y, count=3):
    for i in range(count):
        c.drawString(35, y - 15 * i, LINE)


def table_text(b):
    rows = next(x for x in b.blocks() if x.type == "table").rows
    return [
        ["".join(r.text for x in cell.blocks for r in x.runs) for cell in row]
        for row in rows
    ]


def test_raised_note_numbers(tmp_path):
    def draw(c):
        text = "The bridge was closed in spring."
        c.drawString(35, 400, text)
        c.setFont("Helvetica", 7)
        c.drawString(35 + c.stringWidth(text, "Helvetica", 12), 405, "1")
        c.setFont("Helvetica", 5)
        c.drawString(35, 83, "1")
        c.setFont("Helvetica", 8)
        c.drawString(39, 80, "See the parish record.")

    b, stats = drawn(tmp_path, draw)
    assert stats["linkedNotes"] == 1
    note = next(x for x in b.blocks() if x.type == "note")
    assert [r.text for x in b.blocks() for r in x.runs if r.noteId == note.id] == ["1"]


def test_borderless_tables(tmp_path):
    def words(c):
        prose(c, 500)
        for i, row in enumerate(
            [("Name", "Role"), ("Anna Reed", "Ferry pilot"), ("Tom Hale", "Cook")]
        ):
            c.drawString(35, 400 - 18 * i, row[0])
            c.drawString(230, 400 - 18 * i, row[1])

    b, _ = drawn(tmp_path, words)
    assert table_text(b) == [
        ["Name", "Role"],
        ["Anna Reed", "Ferry pilot"],
        ["Tom Hale", "Cook"],
    ]


def test_number_table_keeps_its_header(tmp_path):
    def numbers(c):
        for i in range(5):
            c.drawString(35, 420 - 18 * i, f"Port {i}" if i else "Port")
            c.drawRightString(300, 420 - 18 * i, str(i * 20) if i else "Boats")

    b, _ = drawn(tmp_path, numbers)
    assert table_text(b)[0] == ["Port", "Boats"] and len(table_text(b)) == 5


def test_contents_page_is_not_a_table(tmp_path):
    def contents(c):
        c.drawString(35, 520, "Contents")
        for i in range(6):
            c.drawString(35, 480 - 18 * i, "The Crossing " + "ABCDEF"[i])
            c.drawRightString(300, 480 - 18 * i, str(3 + i * 9))

    b, _ = drawn(tmp_path, contents)
    assert not any(x.type == "table" for x in b.blocks())


def test_unclear_region_leaves_the_rest_flowing(tmp_path):
    from backend.source_check import fidelity

    def loose(c):
        prose(c, 520, 6)
        c.setFont("Helvetica", 9)
        for y, x in ((400, 35), (400, 120), (397, 240), (388, 60), (386, 200)):
            c.drawString(x, y, "loose words")
        c.setFont("Helvetica", 12)
        prose(c, 330, 6)

    b, stats = drawn(tmp_path, loose)
    assert stats["regionPages"] == [1] and not stats["imagePages"]
    assert len(b.assets) == 1 and "loose words" in b.assets[0].alt
    text = " ".join(r.text or "" for x in b.blocks() for r in x.runs)
    assert text.count(LINE) == 12
    result = fidelity(tmp_path / "drawn.pdf", b, tmp_path / "drawn.epub")
    assert result["status"] == "explained" and result["linesInPictures"]


def test_turned_page_keeps_its_text(tmp_path):
    def turned(c):
        c.saveState()
        c.rotate(90)
        for i in range(6):
            c.drawString(60, -60 - 15 * i, LINE)
        c.restoreState()
        c.setPageRotation(90)

    b, stats = drawn(tmp_path, turned)
    assert not stats["imagePages"] and not b.assets
    assert sum(LINE in (r.text or "") for x in b.blocks() for r in x.runs) == 6


def test_nested_bookmarks_reach_reflow_navigation(tmp_path):
    def nested(c):
        for i, (title, level) in enumerate(
            (("Chapter 1", 0), ("The House", 1), ("Chapter 2", 0), ("The Road", 1))
        ):
            c.bookmarkPage(str(i))
            c.addOutlineEntry(title, str(i), level=level)
            c.setFont("Helvetica-Bold", 12 if level else 16)
            c.drawString(35, 500, title)
            c.setFont("Helvetica", 12)
            prose(c, 460)
            c.showPage()

    b, stats = drawn(tmp_path, nested)
    assert [(n.label, [x.label for x in n.children]) for n in b.toc] == [
        ("Chapter 1", ["The House"]),
        ("Chapter 2", ["The Road"]),
    ]
    assert stats["pageKinds"] == ["text"] * 4


def test_binary_doc_notes():
    from pathlib import Path

    path = Path(__file__).with_name("fixtures") / "notes.doc"
    b = extract(path, language="en", title="T", author="A")
    notes = {x.id: x.runs[0].text for x in b.blocks() if x.type == "note"}
    assert list(notes.values()) == [
        "See the parish record, volume one.",
        "The timetable is lost.",
    ]
    linked = [r.noteId for x in b.blocks() for r in x.runs if r.noteId]
    assert linked == list(notes)


@pytest.mark.parametrize(
    "left, right",
    [
        ("Left passage {}.", "Right passage {}."),
        ("Anchors {}", "Harbours {}"),
        ("and the tide {}", "then the boats {}"),
    ],
)
def test_short_columns_under_a_heading_are_not_tables(tmp_path, left, right):
    def columns(c):
        prose(c, 520, 1)
        for i in range(3):
            c.drawString(35, 440 - 18 * i, left.format(i))
            c.drawString(235, 440 - 18 * i, right.format(i))

    b, _ = drawn(tmp_path, columns)
    assert not any(x.type == "table" for x in b.blocks())


def note_text(b):
    notes = {
        x.id: "".join(r.text or "" for r in x.runs)
        for x in b.blocks()
        if x.type == "note"
    }
    return [notes[r.noteId] for x in b.blocks() for r in x.runs if r.noteId]


def test_symbol_notes(tmp_path):
    def draw(c):
        c.drawString(
            35, 400, "The bridge was closed in spring.* Nobody could cross it."
        )
        c.setFont("Helvetica", 8)
        c.drawString(35, 80, "* See the parish record.")

    b, _ = drawn(tmp_path, draw)
    assert note_text(b) == ["* See the parish record."]


def test_note_continues_on_the_next_page(tmp_path):
    def draw(c):
        c.drawString(35, 400, "The bridge was closed in spring.[1] Nobody crossed it.")
        c.setFont("Helvetica", 8)
        c.drawString(35, 80, "[1] See the parish record, which was kept by")
        c.showPage()
        c.setFont("Helvetica", 12)
        prose(c, 500)
        c.setFont("Helvetica", 8)
        c.drawString(35, 80, "the ferry pilot until the war.")

    b, _ = drawn(tmp_path, draw)
    assert note_text(b) == [
        "[1] See the parish record, which was kept by the ferry pilot until the war."
    ]


@pytest.mark.parametrize("repeated", [False, True])
def test_endnote_section(tmp_path, repeated):
    def draw(c):
        for i, number in enumerate((1, 1 if repeated else 2), 1):
            c.setFont("Helvetica-Bold", 18)
            c.drawString(35, 500, f"Chapter {i}")
            c.setFont("Helvetica", 12)
            prose(c, 460)
            c.drawString(
                35, 380, f"The bridge was closed that year.[{number}] We left."
            )
            c.showPage()
        c.setFont("Helvetica-Bold", 18)
        c.drawString(35, 500, "Notes")
        c.setFont("Helvetica", 12)
        c.drawString(35, 460, "1. See the parish record.")
        c.drawString(35, 430, "2. The timetable is lost.")

    b, _ = drawn(tmp_path, draw)
    expected = ["1. See the parish record.", "2. The timetable is lost."]
    assert note_text(b) == ([] if repeated else expected)


def test_chapter_word_number_and_wrapped_title(tmp_path):
    def draw(c):
        for number in ("ELEVEN", "TWELVE"):
            for i, (text, size) in enumerate(
                (
                    ("CHAPTER", 18),
                    (number, 18),
                    ("The Long Journey", 14),
                    ("Across the Mountains", 14),
                )
            ):
                c.setFont("Helvetica-Bold", size)
                c.drawCentredString(210, 520 - 24 * i, text)
            c.setFont("Helvetica", 12)
            prose(c, 380, 8)
            c.showPage()

    b, _ = drawn(tmp_path, draw)
    assert [n.label for n in b.toc] == [
        "CHAPTER ELEVEN The Long Journey Across the Mountains",
        "CHAPTER TWELVE The Long Journey Across the Mountains",
    ]


def test_three_columns_between_full_width_lines(tmp_path):
    def draw(c):
        c.setFont("Helvetica-Bold", 18)
        c.drawString(35, 540, "A Full Width Heading Above Them")
        c.setFont("Helvetica", 9)
        for k in range(3):
            for i in range(12):
                c.drawString(
                    35 + k * 125, 490 - 13 * i, f"{'abc'[k]}{i} the river rose at night"
                )
        c.setFont("Helvetica", 12)
        prose(c, 280, 4)

    b, stats = drawn(tmp_path, draw)
    text = " ".join("".join(r.text or "" for r in x.runs) for x in b.blocks())
    places = [
        text.index(v) for v in ("Heading", "a0 ", "a11 ", "b0 ", "b11 ", "c0 ", "c11 ")
    ]
    assert places == sorted(places) and text.index(LINE) > places[-1]
    assert not stats["imagePages"]


def test_table_cells_that_wrap(tmp_path):
    def draw(c):
        prose(c, 560, 2)
        c.setFont("Helvetica", 11)
        for i, (name, role, more) in enumerate(
            (
                ("Name", "Role", ""),
                ("Anna Reed", "Ferry pilot and", "harbour clerk"),
                ("Tom Hale", "Ship cook", ""),
                ("Eve Lind", "Night watch and", "lamp keeper"),
            )
        ):
            c.drawString(35, 480 - 36 * i, name)
            c.drawString(230, 480 - 36 * i, role)
            if more:
                c.drawString(230, 467 - 36 * i, more)

    b, _ = drawn(tmp_path, draw)
    assert table_text(b) == [
        ["Name", "Role"],
        ["Anna Reed", "Ferry pilot and harbour clerk"],
        ["Tom Hale", "Ship cook"],
        ["Eve Lind", "Night watch and lamp keeper"],
    ]


@pytest.mark.parametrize("between", [False, True])
def test_table_continues_on_the_next_page(tmp_path, between):
    def draw(c):
        prose(c, 560, 2)
        for page in range(2):
            top = 480 if page else 300
            if page and between:
                c.drawString(35, 505, "This paragraph separates the two tables here.")
            for i in range(9):
                c.drawString(
                    35, top - 24 * i, f"Port {'ABCDEFGHIJKLMNOPQR'[i + 9 * page]}"
                )
                c.drawRightString(300, top - 24 * i, str((i + 9 * page) * 11 + 10))
            c.showPage()
            c.setFont("Helvetica", 12)

    b, stats = drawn(tmp_path, draw)
    tables = [len(x.rows) for x in b.blocks() if x.type == "table"]
    assert tables == ([9, 9] if between else [18])
    assert stats["joinedTables"] == (not between)


def test_typed_table_and_notes(tmp_path):
    from backend.word_structure import clean_typing, prepare

    doc = Document()
    doc.add_paragraph("Chapter 1")
    doc.add_paragraph("The bridge was closed that year.[1] " + PROSE * 3)
    for row in ("Name\tRole", "Anna\tPilot", "Tom\tCook"):
        doc.add_paragraph(row)
    doc.add_paragraph(PROSE * 3)
    doc.add_paragraph("Notes")
    doc.add_paragraph("[1] See the parish record.")
    path = tmp_path / "typed.docx"
    doc.save(path)
    b = clean_typing(prepare(extract(path, language="en", title="T", author="A"))[0])
    assert table_text(b) == [["Name", "Role"], ["Anna", "Pilot"], ["Tom", "Cook"]]
    assert note_text(b) == ["[1] See the parish record."]
    build(b, "preserve", tmp_path / "typed.epub")
    compare(b, tmp_path / "typed.epub", "preserve")


@pytest.mark.parametrize("name", ["notes", "raw", "styled", "paginated"])
def test_binary_doc_is_compared_with_the_epub(tmp_path, name):
    from pathlib import Path

    from backend.source_check import fidelity

    path = Path(__file__).with_name("fixtures") / f"{name}.doc"
    b = extract(path, language="en", title="T", author="A")
    output = tmp_path / "doc.epub"
    build(b, "preserve", output)
    result = fidelity(path, b, output)
    assert result["method"] == "word_binary" and result["paragraphs"]
    assert result["status"] in ("match", "explained"), result
    # Losing one paragraph must be noticed.
    victim = next(x for x in b.blocks() if x.type == "paragraph" and x.runs)
    for run in victim.runs:
        run.text = "Something else entirely" if run.text else run.text
    output.unlink()
    build(b, "preserve", output)
    assert fidelity(path, b, output)["missing"] > result["missing"]
