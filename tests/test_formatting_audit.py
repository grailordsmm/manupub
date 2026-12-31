"""Formatting that the 2026-12-31 audit found lost or changed on the way to an EPUB."""

import re
from io import BytesIO
from types import SimpleNamespace
from zipfile import ZipFile

import pytest
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt
from PIL import Image

from backend import epub
from backend.markup import generic
from backend.pdf.hyphens import opens_word
from backend.pdf.layout import Line, Word, drop_caps, lines
from backend.pdf.structure import poem_lines
from backend.verse import reads_as_verse
from backend.word import extract
from backend.word_structure import clean_typing, prepare

PROSE = [
    "The harbour was quiet when Mara came down the steps with the lamp in her hand.",
    "She had read it twice already, once in the kitchen and once on the landing.",
    "A gull turned over the slate roofs, and behind her somebody closed a door.",
]
POEM = [
    "The tide went out before the light",
    "and left the harbour bare,",
    "a rope, a stone, a single boat,",
    "the salt still in the air.",
]
SONNET = [
    "Shall I compare thee to a summer's day?",
    "Thou art more lovely and more temperate:",
    "Rough winds do shake the darling buds of May,",
    "And summer's lease hath all too short a date:",
]


def manuscript():
    d = Document()
    d.core_properties.title, d.core_properties.author = "Harbour", "Ada Lane"
    return d


def type_lines(d, values):
    return [d.add_paragraph(v) for v in values]


def read(d, folder):
    d.save(folder / "book.docx")
    return extract(folder / "book.docx", language="en")


def styled(book):
    return clean_typing(prepare(book)[0])


def words(block):
    return "".join(r.text or "\n" for r in block.runs)


def packed(book, folder, mode="preserve"):
    path = folder / f"{mode}.epub"
    epub.build(book, mode, path)
    epub.compare(book, path, mode)
    with ZipFile(path) as z:
        names = [n for n in z.namelist() if n.endswith((".xhtml", ".css"))]
        return "".join(z.read(n).decode() for n in names if not n.endswith("nav.xhtml"))


def rule(text, name):
    return re.search(rf"\.{name} \{{(.*?)\}}", text, re.DOTALL)[1]


@pytest.mark.parametrize("poem", [POEM, SONNET])
def test_poem_typed_line_by_line(tmp_path, poem):
    d = manuscript()
    d.add_heading("Chapter 1", 1)
    type_lines(d, [*PROSE, "", *poem, "", *poem, "", *PROSE])
    book = read(d, tmp_path)
    found = [b for b in styled(book).blocks() if b.wordRole == "verse"]
    assert [words(b) for b in found] == ["\n".join(poem)] * 2
    page = packed(styled(book), tmp_path, "fiction-hearth")
    assert page.count('class="verse"') == 2


def test_poetry_book_titles_become_chapters(tmp_path):
    d = manuscript()
    titles = ["Harbour Song", "Winter Letters", "The Long Field"]
    for title in titles:
        p = d.add_paragraph()
        p.add_run(title).bold = True
        p.paragraph_format.page_break_before = True
        type_lines(d, [*POEM, "", *POEM, ""])
    book = styled(read(d, tmp_path))
    assert [n.label for n in book.toc] == titles
    assert sum(b.wordRole == "verse" for b in book.blocks()) == 6


@pytest.mark.parametrize(
    "values",
    [
        ["“Where were you?”", "“Out.”", "“Out where?”", "“Just out.”"],
        ["He waited.", "Nothing happened.", "The clock ticked.", "He left."],
        ["Ada Lane,", "14 Harbour Street,", "Port Ellen,", "Scotland"],
        ["Eggs", "Flour", "Two lemons", "A pinch of salt"],
        ["eggs and butter", "two bags of flour", "a little salt", "one ripe lemon"],
        ["two cups of flour, sifted,", "a pinch of salt,", "three cups of warm milk"],
        ["hey, are you there", "yes, just got in", "good, i was worried"],
        ["Harbour Song", "Winter Letters", "The Long Field"],
        ["It was an extra-", "ordinary, well-", "known harbour in the Anglo-", "Saxon"],
        ["Harbour Song 7", "Winter Letters 12", "The Long Field 31"],
        [
            "The harbour was quiet when Mara came",
            "down the steps with the lamp in her",
            "hand and the letter in her coat, and she",
            "had read it twice already, once in the",
            "kitchen.",
        ],
    ],
)
def test_short_lines_that_are_no_poem(tmp_path, values):
    assert not reads_as_verse(values)
    d = manuscript()
    d.add_heading("Chapter 1", 1)
    type_lines(d, [*PROSE, "", *values, "", *PROSE])
    assert not any(b.wordRole == "verse" for b in styled(read(d, tmp_path)).blocks())


def test_word_drop_cap_returns_to_its_word(tmp_path):
    d = manuscript()
    for number, (cap, rest) in enumerate([("T", PROSE[0][1:]), ("A", PROSE[2][1:])], 1):
        d.add_heading(f"Chapter {number}", 1)
        p = d.add_paragraph()
        p.add_run(cap).font.size = Pt(58)
        frame = OxmlElement("w:framePr")
        frame.set(qn("w:dropCap"), "drop")
        p._p.get_or_add_pPr().insert(0, frame)
        type_lines(d, [rest, PROSE[1]])
    book = read(d, tmp_path)
    assert [words(b) for b in book.blocks()] == [
        "Chapter 1",
        PROSE[0],
        PROSE[1],
        "Chapter 2",
        PROSE[2],
        PROSE[1],
    ]
    assert not any(r.style for b in book.blocks() for r in b.runs)


def test_keep_uses_default_spacing_and_undoes_large_type(tmp_path):
    d = manuscript()
    d.add_heading("Chapter 1", 1)
    d.add_paragraph(PROSE[0])
    big = d.styles.add_style("Big", 1)
    big.font.size = Pt(24)
    big.paragraph_format.left_indent = Pt(36)
    big.paragraph_format.space_before = Pt(12)
    d.add_paragraph("Large and inset", style=big)
    page = packed(read(d, tmp_path), tmp_path)
    # Word's own template asks for 10 points after and 1.15 lines.
    assert "margin-bottom: 0.833em" in rule(page, "normal")
    assert "line-height: 1.38" in rule(page, "normal")
    assert "margin-left: 1.5em" in rule(page, "big")
    assert "margin-top: 0.5em" in rule(page, "big")


def test_contextual_and_automatic_spacing(tmp_path):
    d = manuscript()
    style = d.styles.add_style("Close", 1)
    style.paragraph_format.space_after = Pt(12)
    style.element.get_or_add_pPr().append(OxmlElement("w:contextualSpacing"))
    web = d.styles.add_style("Web", 1)
    spacing = OxmlElement("w:spacing")
    spacing.set(qn("w:after"), "100")
    spacing.set(qn("w:afterAutospacing"), "1")
    web.element.get_or_add_pPr().append(spacing)
    d.add_heading("Chapter 1", 1)
    for value in PROSE:
        d.add_paragraph(value, style=style)
    d.add_paragraph(PROSE[0], style=web)
    book = read(d, tmp_path)
    after = [book.styles[b.style].afterPt for b in book.blocks()][1:]
    assert after == [0, 0, 12, 14]


def test_light_heading_stays_light(tmp_path):
    d = manuscript()
    d.styles["Heading 1"].font.bold = False
    d.add_heading("Chapter 1", 1)
    d.add_paragraph(PROSE[0])
    assert "font-weight: normal" in rule(
        packed(read(d, tmp_path), tmp_path), "heading-1"
    )


@pytest.mark.parametrize(
    ("name", "kind"),
    [
        ("Calibri", "sans-serif"),
        ("Noto Sans", "sans-serif"),
        ("Courier New", "monospace"),
        ("Brush Script MT", "cursive"),
        ("Garamond", "serif"),
    ],
)
def test_fallback_family(name, kind):
    assert generic(name) == kind


@pytest.mark.parametrize("mode", ["preserve", "fiction-hearth"])
def test_picture_size_side_and_crop(tmp_path, mode):
    art = Image.new("RGB", (800, 400), (200, 0, 0))
    art.paste((0, 160, 0), (400, 0, 800, 400))
    data = BytesIO()
    art.save(data, "PNG")
    d = manuscript()
    d.add_heading("Chapter 1", 1)
    d.add_paragraph(PROSE[0])
    for width in (2, 6):
        data.seek(0)
        p = d.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run().add_picture(data, width=Inches(width))
        crop = OxmlElement("a:srcRect")
        crop.set("l", "50000")
        next(p._p.iter(qn("a:blip"))).addnext(crop)
    book = read(d, tmp_path)
    # The hidden half must not come back. A picture as wide as the text fills it.
    for asset in book.assets:
        assert (asset.width, asset.height) == (400, 400)
        with Image.open(BytesIO(book._files[asset.key])) as shown:
            assert shown.convert("RGB").getpixel((3, 3)) == (0, 160, 0)
    assert [b.widthPt for b in book.blocks() if b.assetId] == [144, None]
    page = packed(book if mode == "preserve" else styled(book), tmp_path, mode)
    assert re.findall(r'<img[^>]*width="(\d+)"', page) == ["192"]
    if mode == "preserve":
        assert "text-align: center" in rule(page, "normal-v2")


def test_table_without_lines_gains_none(tmp_path):
    d = manuscript()
    d.add_heading("Chapter 1", 1)
    for style in (None, "Table Grid"):
        table = d.add_table(rows=1, cols=2, style=style)
        table.cell(0, 0).text, table.cell(0, 1).text = "Tide", "High"
        d.add_paragraph(PROSE[0])
    book = read(d, tmp_path)
    assert [b.borderless for b in book.blocks() if b.rows] == [True, False]
    assert packed(book, tmp_path).count('class="borderless"') == 1


def line(text, top, left=60, size=11, font="Body"):
    found, x = [], left
    for value in text.split():
        right = x + len(value) * size * 0.5
        found.append(Word(value, x, top, right, top + size, size, font))
        x = right + size * 0.3
    return found


def test_pdf_drop_cap_joins_the_first_line():
    cap = Word("T", 60, 98, 90, 130, 32, "Fancy")
    first = line("he harbour was quiet when Mara", 100, 92)
    second = line("came down with the lamp in her", 115, 92)
    third = line("hand and the letter in her coat today", 130)
    drop_caps([cap, *first, *second, *third], lambda a, b: opens_word("en", a, b))
    rows = lines([cap, *first, *second, *third], 1)
    assert rows[0].text == "The harbour was quiet when Mara"
    assert [r.left for r in rows] == [60, 60, 60]


@pytest.mark.parametrize(
    ("initial", "rest", "one"),
    [("T", "he", True), ("A", "gull", False), ("A", "fter", True), ("I", "ran", False)]
    + [("I", "nside", True), ("“I", "’ve", True)],
)
def test_dropped_letter_or_word(initial, rest, one):
    assert bool(opens_word("en", initial, rest)) == one


def test_large_letter_beside_one_line_stays():
    cap = Word("A", 60, 98, 90, 130, 32)
    row = line("section title", 110, 92)
    drop_caps([cap, *row], lambda a, b: True)
    assert cap.size == 32 and not row[0].glued


def printed(values, top=100, left=60):
    return [Line(1, line(v, top + 15 * i, left)) for i, v in enumerate(values)]


def test_pdf_poem_on_the_prose_margin():
    page = SimpleNamespace(widthPt=396, number=1)
    poem = printed(POEM)
    prose = printed(
        ["The harbour was quiet when Mara came down the steps with"] * 3, 200
    )
    speech = printed(["“Where were you?”", "“Out.”", "“Out where?”"], 300)
    poem_lines([([*poem, *prose, *speech], page)])
    assert {l.hint for l in poem} == {"verse"}
    assert {l.hint for l in [*prose, *speech]} == {None}
