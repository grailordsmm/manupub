"""Layered PDF export, actual browser rendering and failure boundaries."""

import os
from io import BytesIO
from zipfile import ZipFile

import pytest
from lxml import etree as ET
from PIL import Image, ImageChops, ImageDraw, ImageStat
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont

from backend.pdf import advanced, layers
from backend.pdf.fixed import fixed
from backend.pdf.source import open_pdf
from examples.pdf_samples import canvas


def test_sparse_panels_and_full_bleed():
    image = Image.new("RGB", (420, 560), "white")
    pen = ImageDraw.Draw(image)
    for left in (15, 220):
        pen.rectangle((left, 20, left + 185, 540), outline="black", width=3)
    assert len(advanced.comic.detect(image)) == 2
    assert advanced.comic.detect(Image.new("RGB", image.size, "navy")) == []


@pytest.mark.parametrize(
    "kind", ["scan", "flattened", "spread", "comic", "recipe", "rotated"]
)
def test_automatic_engine(tmp_path, kind):
    src = tmp_path / f"{kind}.pdf"
    c = canvas(src)
    image = Image.new("RGB", (420, 560), "white")
    pen = ImageDraw.Draw(image)
    if kind in ("recipe", "comic"):
        for x in (10, 220):
            pen.rectangle((x, 10, x + 190, 550), fill="teal")
    elif kind == "scan":
        for y in range(20, 500, 18):
            pen.text((20, y), "The printed words of a scanned book. " * 2, fill="black")
    else:
        pen.rectangle((0, 0, 419, 559), fill="teal")
    if kind == "spread":
        c._doc.Catalog.setPageLayout("TwoPageLeft")
        c.setViewerPreference("Direction", "R2L")
    c.drawImage(ImageReader(image), 0, 0)
    if kind == "recipe":
        c.drawString(25, 490, "Ingredients and directions")
    if kind == "rotated":
        c.rotate(15)
        c.drawString(75, 250, "Turned note")
    if kind == "scan":
        text = c.beginText(20, 500)
        text.setTextRenderMode(3)
        text.textLine("An invisible OCR layer")
        c.drawText(text)
    c.save()
    with open_pdf(src, language="en") as (pdf, _, _, _):
        plan = advanced.analyze_fixed(pdf)
    assert plan["engine"] == (
        "advanced" if kind in ("spread", "comic", "recipe") else "image"
    )
    assert plan["panelPages"] == ([1] if kind == "comic" else [])
    assert plan["layerPages"] == ([1] if kind == "recipe" else [])
    if kind == "spread":
        assert (plan["direction"], plan["firstPageSide"]) == ("rtl", "left")


def test_one_unreliable_page_keeps_other_pages_live(illustrated, monkeypatch):
    original = advanced.separate
    pages = iter(range(1, 5))

    def fail_second(page, *args):
        if next(pages) == 2:
            raise ValueError("Artwork mismatch")
        return original(page, *args)

    monkeypatch.setattr(advanced, "separate", fail_second)
    path, stats, _ = make(illustrated)
    assert [row["page"] for row in stats["fallbackPages"]] == [2]
    assert stats["liveTextPages"] == 2
    assert stats["layerPages"] == [1, 3]
    with ZipFile(path) as z:
        assert b"<text " in z.read("EPUB/page-1.xhtml")
        assert b"<text " not in z.read("EPUB/page-2.xhtml")
        assert b"<text " in z.read("EPUB/page-3.xhtml")


@pytest.mark.parametrize("failure", ["inspection", "isolation", "size"])
def test_automatic_image_retry(tmp_path, monkeypatch, failure):
    from backend.pdf import fixed as standard

    src = tmp_path / "lettering.pdf"
    dest = src.with_suffix(".epub")
    c = canvas(src)
    c.drawString(50, 400, "A line of lettering")
    c.save()

    def fail(*_):
        raise advanced.pdfium.PdfiumError("No isolated objects")

    if failure == "inspection":
        monkeypatch.setattr(advanced.pdfium, "PdfDocument", fail)
    elif failure == "isolation":
        monkeypatch.setattr(advanced, "separate", fail)
    else:
        monkeypatch.setattr(advanced, "LIMIT", 10)
    monkeypatch.setattr(
        standard,
        "qualify",
        lambda src, out, *, verify, **_: verify(src) or {"gates": {}},
    )
    result = fixed(src, dest, language="en")
    assert result["fixedEngine"] == "image" and result["textPages"] == 1


@pytest.fixture
def illustrated(tmp_path):
    pdfmetrics.registerFont(TTFont("Story", "backend/fonts/alegreya/alegreya.ttf"))
    path = tmp_path / "story.pdf"
    c = canvas(path)
    c.bookmarkPage("cover")
    c.addOutlineEntry("The Café", "cover")
    c.drawImage(ImageReader(Image.new("RGB", (42, 56), "#cfdddb")), 0, 0, 420, 560)
    c.setFillColorRGB(0.1, 0.2, 0.3)
    c.setFont("Story", 32)
    c.drawString(42, 460, "The Café")
    c.drawImage(ImageReader(Image.new("RGB", (30, 40), "#af3825")), 30, 25, 180, 240)
    c.showPage()
    c.bookmarkPage("comic")
    c.addOutlineEntry("Four frames", "comic")
    for x, y in [(10, 290), (220, 290), (10, 10), (220, 10)]:
        c.setFillColorRGB(x / 400, y / 600, 0.25)
        c.rect(x, y, 190, 260, stroke=0, fill=1)
    c.setFont("Story", 16)
    c.setFillColorRGB(1, 1, 1)
    c.drawString(35, 488, "One")
    c.showPage()
    c.setFont("Helvetica", 18)
    c.drawString(30, 400, "Ingredients")
    c.saveState()
    c.translate(220, 120)
    c.rotate(35)
    c.drawString(0, 0, "Painted note")
    c.restoreState()
    c.showPage()
    c.drawImage(ImageReader(Image.new("RGB", (42, 56), "#634252")), 0, 0, 420, 560)
    c.save()
    return path


def make(path, spread=None):
    dest = path.with_suffix(".epub")
    with open_pdf(path, language="en") as (pdf, _, _, meta):
        if spread:
            from pypdf.generic import DictionaryObject, NameObject

            root = pdf.reader.root_object
            root[NameObject("/PageLayout")] = NameObject(
                "/TwoPageLeft" if spread == "rtl" else "/TwoPageRight"
            )
            if spread == "rtl":
                root[NameObject("/ViewerPreferences")] = DictionaryObject(
                    {NameObject("/Direction"): NameObject("/R2L")}
                )
        stats, hashes = advanced.build(
            pdf, meta, dest, 144, None, advanced.analyze_fixed(pdf)
        )
    advanced.verify(dest, hashes)
    return dest, stats, hashes


def test_layers_and_panels(illustrated):
    path, stats, hashes = make(illustrated, spread="ltr")
    assert stats["embeddedFonts"] == 1
    assert stats["liveTextPages"] == 3
    assert stats["standardFontPages"] == [3]
    assert stats["paintedTextPages"] == [3]
    assert stats["imageOnlyPages"] == [4]
    assert stats["fallbackPages"] == []
    assert stats["panelCount"] == 4
    assert stats["panels"][0]["page"] == 2
    with ZipFile(path) as z:
        opf = ET.fromstring(z.read("EPUB/content.opf"))
        assert opf.find("{*}spine").get("page-progression-direction") == "ltr"
        assert [e.get("properties") for e in opf.findall(".//{*}itemref")] == [
            "page-spread-right",
            "page-spread-left",
        ] * 2
        assert (
            opf.find('.//{*}item[@properties="cover-image"]').get("href")
            == "images/cover.png"
        )
        doc = ET.fromstring(z.read("EPUB/page-1.xhtml"))
        svg = doc.find(".//{*}svg")
        assert [ET.QName(n).localname for n in svg] == [
            "title",
            "image",
            "text",
            "image",
        ]
        assert svg[2].text == "The Café"
        assert svg[2].get("y") == "200" and svg[2].get("x").startswith("84 ")
        assert "font-family:face" in svg[2].get("style")
        assert len([k for k in z.namelist() if k.endswith(".ttf")]) == 1
        assert b"The Caf" in z.read("EPUB/nav.xhtml")
        assert (
            len(
                ET.fromstring(z.read("EPUB/page-2.xhtml")).findall(
                    './/{*}a[@class="panel"]'
                )
            )
            == 4
        )
    with pytest.raises(ValueError, match="Changed fixed-layout"):
        advanced.verify(path, {**hashes, "EPUB/page-1.xhtml": b"wrong"})


def test_restricted_font_and_rtl(illustrated, monkeypatch):
    def forbidden(_):
        raise ValueError("Restricted")

    monkeypatch.setattr(layers, "permissions", forbidden)
    path, stats, _ = make(illustrated, spread="rtl")
    assert stats["embeddedFonts"] == 0
    assert stats["paintedTextPages"] == [3]
    assert stats["fallbackPages"] == [] and stats["outlinedTextPages"] == [1, 2]
    boxes = stats["panels"][0]["boxes"]
    assert boxes[0][0] > boxes[1][0]
    with ZipFile(path) as z:
        assert b'page-progression-direction="rtl"' in z.read("EPUB/content.opf")
        assert b'properties="page-spread-left"' in z.read("EPUB/content.opf")
        assert not any(name.endswith(".ttf") for name in z.namelist())
        assert b"<text " not in z.read("EPUB/page-1.xhtml")


def test_fallback_and_auto_spreads(illustrated, monkeypatch):
    def failed(*args):
        raise ValueError("Unreliable separation")

    monkeypatch.setattr(advanced, "separate", failed)
    with open_pdf(illustrated, language="en") as (pdf, _, _, _meta):
        from pypdf.generic import NameObject

        assert advanced.binding(pdf.reader) == (None, None)
        pdf.reader.root_object[NameObject("/PageLayout")] = NameObject("/TwoPageLeft")
        assert advanced.binding(pdf.reader) == ("ltr", "left")
    path, stats, _ = make(illustrated)
    assert [row["page"] for row in stats["fallbackPages"]] == [1, 2, 3]
    assert stats["liveTextPages"] == 0 and stats["panelCount"] == 4
    with ZipFile(path) as z:
        assert b"page-spread-" not in z.read("EPUB/content.opf")
        assert b"page-text" in z.read("EPUB/page-1.xhtml")
        assert b"images/art-1-0.png" in z.read("EPUB/page-1.xhtml")


def test_web_links_keep_live_text(tmp_path):
    src = tmp_path / "links.pdf"
    c = canvas(src)
    c.drawString(50, 400, "Visit our website")
    c.linkURL("https://example.com/", (50, 395, 150, 415))
    c.showPage()
    c.drawString(50, 400, "A page with a comment")
    c.textAnnotation("Check this", (50, 300, 70, 320))
    c.save()
    path, stats, _ = make(src)
    assert stats["layerPages"] == [1]
    # A comment can draw on the page, so it still needs the whole picture.
    assert [row["page"] for row in stats["fallbackPages"]] == [2]
    with ZipFile(path) as z:
        assert b">Visit our website</text>" in z.read("EPUB/page-1.xhtml")


@pytest.mark.parametrize("kind", ["drawn", "damaged"])
def test_other_link_keeps_page_image(tmp_path, kind):
    from pypdf import PdfWriter
    from pypdf.generic import DictionaryObject, NameObject, NullObject

    plain, src = tmp_path / "plain.pdf", tmp_path / "drawn.pdf"
    c = canvas(plain)
    c.drawString(50, 400, "Visit our website")
    c.linkURL("https://example.com/", (50, 395, 150, 415))
    c.save()
    writer = PdfWriter(clone_from=plain)
    notes = writer.pages[0]["/Annots"]
    if kind == "drawn":
        notes[0].get_object()[NameObject("/AP")] = DictionaryObject()
    else:
        notes.append(NullObject())
    writer.write(src)
    _, stats, _ = make(src)
    assert stats["layerPages"] == []
    assert [row["page"] for row in stats["fallbackPages"]] == [1]


def test_artwork_text_is_searchable_beside_live_text(tmp_path):
    src = tmp_path / "mixed.pdf"
    c = canvas(src)
    c.beginForm("sign")
    c.drawString(60, 300, "Harbour Street")
    c.endForm()
    c.drawString(30, 480, "A live sentence")
    c.doForm("sign")
    c.saveState()
    c.setFillAlpha(0.5)
    c.drawString(30, 200, "A faded")
    c.drawString(78, 200, "sentence")
    c.restoreState()
    c.saveState()
    c.translate(220, 120)
    c.rotate(35)
    c.drawString(0, 0, "Turned note")
    c.restoreState()
    c.save()
    path, stats, _ = make(src)
    assert stats["liveTextPages"] == 1 and stats["paintedTextPages"] == [1]
    with ZipFile(path) as z:
        doc = ET.fromstring(z.read("EPUB/page-1.xhtml"))
    assert [e.text for e in doc.iterfind(".//{*}text")] == ["A live sentence"]
    hidden = doc.findall('.//{*}div[@class="page-text"]/{*}p')
    # Live words are never repeated, or search would find them twice.
    assert sorted(e.text for e in hidden) == [
        "A faded sentence",
        "Harbour Street",
        "Turned note",
    ]
    styles = {e.text: e.get("style") for e in hidden}
    left, top = (
        int(part.split(":")[1].removesuffix("px"))
        for part in styles["Harbour Street"].split(";")[:2]
    )
    assert abs(left - 120) <= 4 and 480 <= top <= 520


@pytest.fixture
def lettering(tmp_path, monkeypatch):
    """Text whose font may not be embedded, over a picture, then stretched."""

    def forbidden(_):
        raise ValueError("Restricted")

    monkeypatch.setattr(layers, "permissions", forbidden)
    pdfmetrics.registerFont(TTFont("Story", "backend/fonts/alegreya/alegreya.ttf"))
    path = tmp_path / "lettering.pdf"
    c = canvas(path)
    c.drawImage(ImageReader(Image.new("RGB", (42, 56), "#cfdddb")), 0, 0, 420, 560)
    c.setFillColorRGB(0.1, 0.2, 0.3)
    c.setFont("Story", 32)
    c.drawString(42, 460, "The Café")
    c.showPage()
    text = c.beginText(40, 400)
    text.setFont("Helvetica", 14)
    text.setHorizScale(97)
    text.textLine("Justified words")
    c.drawText(text)
    c.save()
    return path


def test_unembeddable_type_becomes_shapes(lettering):
    path, stats, _ = make(lettering)
    assert stats["outlinedTextPages"] == stats["layerPages"] == [1, 2]
    assert stats["embeddedFonts"] == stats["liveTextPages"] == 0
    assert stats["fallbackPages"] == stats["paintedTextPages"] == []
    with ZipFile(path) as z:
        assert not any("font" in name for name in z.namelist())
        for number, words in (1, "The Café"), (2, "Justified words"):
            doc = ET.fromstring(z.read(f"EPUB/page-{number}.xhtml"))
            ids = [e.get("id") for e in doc.iterfind(".//{*}defs/{*}path")]
            used = [
                e.get("{http://www.w3.org/1999/xlink}href")[1:]
                for e in doc.iterfind(".//{*}use")
            ]
            assert len(used) == len(words.replace(" ", ""))
            assert len(ids) == len(set(ids)) and set(used) == set(ids)
            hidden = doc.findall('.//{*}div[@class="page-text"]/{*}p')
            assert [e.text for e in hidden] == [words]


def test_wrong_shapes_keep_the_picture(lettering, monkeypatch):
    original = layers.letter

    def wrong(font, char, cache):
        return original(font, "x" if char == "C" else char, cache)

    monkeypatch.setattr(layers, "letter", wrong)
    path, stats, _ = make(lettering)
    assert stats["outlinedTextPages"] == [2]
    assert stats["paintedTextPages"] == [1]
    with ZipFile(path) as z:
        page = z.read("EPUB/page-1.xhtml")
        assert b"<use " not in page and b"The Caf" in page


def test_slow_book_finishes_with_images(lettering, monkeypatch):
    # The first page starts in time and the second after the allowance.
    times = iter([0, 1000])
    monkeypatch.setattr(advanced, "monotonic", lambda: next(times))
    dest = lettering.with_suffix(".epub")
    with open_pdf(lettering, language="en") as (pdf, _, _, meta):
        plan = advanced.analyze_fixed(pdf)
        stats, _ = advanced.build(pdf, meta, dest, 144, None, plan, deadline=100)
    assert stats["outlinedTextPages"] == [1]
    assert stats["fallbackPages"] == [{"page": 2, "reason": "time limit"}]
    with ZipFile(dest) as z:
        page = z.read("EPUB/page-2.xhtml")
        assert b"Justified words" in page and b"<image " in page
        assert b"width=560, height=747" in page


def test_size_limit_counts_packed_text(lettering, monkeypatch):
    path, _, _ = make(lettering)
    with ZipFile(path) as z:
        packed = sum(i.compress_size for i in z.infolist())
        whole = sum(i.file_size for i in z.infolist())
    path.unlink()
    assert packed < whole
    monkeypatch.setattr(advanced, "LIMIT", packed)
    assert make(lettering)[1]["outlinedTextPages"] == [1, 2]


def stretched(c, x, y, *lines):
    """Lines whose letters can only be kept as shapes, one text object each."""
    for i, line in enumerate(lines):
        text = c.beginText(x, y - i * 30)
        text.setFont("Helvetica", 14)
        text.setHorizScale(97)
        text.textOut(line)
        c.drawText(text)


def test_one_wrong_line_keeps_other_shapes(tmp_path, monkeypatch):
    original = layers.letter

    def wrong(font, char, cache):
        return original(font, "x" if char == "Q" else char, cache)

    monkeypatch.setattr(layers, "letter", wrong)
    src = tmp_path / "lines.pdf"
    c = canvas(src)
    stretched(c, 40, 400, "First line", "Quiet line", "Third line")
    c.save()
    path, stats, _ = make(src)
    assert stats["outlinedTextPages"] == stats["paintedTextPages"] == [1]
    with ZipFile(path) as z:
        doc = ET.fromstring(z.read("EPUB/page-1.xhtml"))
    assert len(doc.findall(".//{*}use")) == len("FirstlineThirdline")
    assert len(doc.findall(".//{*}image")) == 1
    hidden = [e.text for e in doc.iterfind('.//{*}div[@class="page-text"]/{*}p')]
    assert hidden == ["First line", "Quiet line", "Third line"]


def test_spaces_are_not_artwork(tmp_path):
    src = tmp_path / "spaces.pdf"
    c = canvas(src)
    c.drawString(40, 400, "A line with a space after it ")
    c.drawString(40, 380, "   ")
    c.drawString(40, 360, "Another line")
    c.save()
    path, stats, _ = make(src)
    assert stats["paintedTextPages"] == [] and stats["liveTextPages"] == 1
    with ZipFile(path) as z:
        assert b"<image " not in z.read("EPUB/page-1.xhtml")


def test_letters_read_as_spaces_stay_visible(tmp_path):
    """A wrong character map must not make printed letters disappear."""
    from pypdf import PdfWriter
    from pypdf.generic import NameObject, StreamObject

    pdfmetrics.registerFont(TTFont("Story", "backend/fonts/alegreya/alegreya.ttf"))
    plain, src = tmp_path / "plain.pdf", tmp_path / "blank.pdf"
    c = canvas(plain)
    c.drawString(40, 400, "A normal line")
    c.setFont("Story", 30)
    c.drawString(40, 300, "HHH")
    c.save()
    writer = PdfWriter(clone_from=plain)
    for font in writer.pages[0]["/Resources"]["/Font"].values():
        font = font.get_object()
        if "/ToUnicode" in font:
            data = font["/ToUnicode"].get_data()
            assert b"<0048>" in data
            stream = StreamObject()
            stream.set_data(data.replace(b"<0048>", b"<0020>"))
            font[NameObject("/ToUnicode")] = writer._add_object(stream)
    writer.write(src)
    path, stats, _ = make(src)
    assert stats["paintedTextPages"] == [1]
    with ZipFile(path) as z:
        assert b"<image " in z.read("EPUB/page-1.xhtml")


def test_captioned_catalog_is_not_a_comic(tmp_path):
    src = tmp_path / "catalog.pdf"
    c = canvas(src)
    c.setFont("Helvetica", 9)
    for x, y in [(15, 320), (220, 320), (15, 50), (220, 50)]:
        c.drawImage(ImageReader(Image.new("RGB", (18, 20), "teal")), x, y, 180, 200)
        c.drawString(x, y - 14, "Harbour, oil on canvas")
    c.save()
    with open_pdf(src, language="en") as (pdf, _, _, _):
        assert advanced.analyze_fixed(pdf)["panelPages"] == []


def spreads(path, crossing=False):
    from reportlab.pdfgen.canvas import Canvas

    c = Canvas(str(path), pagesize=(420, 560))
    c.setTitle("The Sounding Line")
    c.setAuthor("Manupub Samples")
    c.drawString(40, 400, "Cover")
    c.showPage()
    for n in (1, 2):
        c.setPageSize((840, 560))
        c.drawImage(ImageReader(Image.new("RGB", (84, 56), "#cfdddb")), 0, 0, 840, 560)
        c.drawString(60, 400, f"Left words {n}")
        c.drawString(480, 400, f"Right words {n}")
        if crossing and n == 2:
            c.setFont("Helvetica", 40)
            c.drawCentredString(420, 200, "Lighthouse")
        c.showPage()
    c.save()


@pytest.mark.parametrize("crossing", [False, True])
def test_split_double_pages(tmp_path, crossing):
    src, dest = tmp_path / "spreads.pdf", tmp_path / "spreads.epub"
    spreads(src, crossing)
    with open_pdf(src, language="en") as (pdf, _, _, meta):
        plan = advanced.analyze_fixed(pdf)
        assert plan["spreadPages"] == ([] if crossing else [2, 3])
        if crossing:
            return
        assert plan["engine"] == "advanced"
        stats, hashes = advanced.build(pdf, meta, dest, 144, None, plan)
    advanced.verify(dest, hashes)
    assert stats["splitPages"] == [2, 3]
    with ZipFile(dest) as z:
        opf = ET.fromstring(z.read("EPUB/content.opf"))
        # Apple Books lists auto, both and none. Landscape is not among them.
        assert opf.findtext(".//{*}meta[@property='rendition:spread']") == "auto"
        assert [
            (e.get("idref"), e.get("properties")) for e in opf.iterfind(".//{*}itemref")
        ] == [
            ("page-1", "rendition:page-spread-center"),
            ("page-2", "page-spread-left"),
            ("page-2-2", "page-spread-right"),
            ("page-3", "page-spread-left"),
            ("page-3-2", "page-spread-right"),
        ]
        left = ET.fromstring(z.read("EPUB/page-2.xhtml"))
        right = ET.fromstring(z.read("EPUB/page-2-2.xhtml"))
        assert [e.text for e in left.iterfind(".//{*}text")] == ["Left words 1"]
        assert [e.text for e in right.iterfind(".//{*}text")] == ["Right words 1"]
        assert left.find(".//{*}svg").get("viewBox") == "0 0 840 1120"
        assert right.find(".//{*}svg").get("viewBox") == "840 0 840 1120"
        # Both halves show one shared picture, so nothing is cut or stored twice.
        link = "{http://www.w3.org/1999/xlink}href"
        assert left.find(".//{*}image").get(link) == right.find(".//{*}image").get(link)


def wide(path, sizes, lines):
    from reportlab.pdfgen.canvas import Canvas

    c = Canvas(str(path))
    c.setTitle("The Sounding Line")
    c.setAuthor("Manupub Samples")
    for size, words in zip(sizes, lines, strict=True):
        c.setPageSize(size)
        c.setFont("Helvetica", 20)
        for x, y, text in words:
            c.drawString(x, y, text)
        c.showPage()
    c.save()
    with open_pdf(path, language="en") as (pdf, _, _, _):
        return advanced.analyze_fixed(pdf)["spreadPages"]


PAGE, WIDE = (420, 560), (840, 560)
SIDES = [(60, 400, "Left words"), (480, 400, "Right words")]


def test_first_page_stays_whole(tmp_path):
    # Kobo on iOS shows the first page alone, so a split one shifts every pair.
    assert wide(tmp_path / "a.pdf", [WIDE] * 3, [SIDES] * 3) == [2, 3]


def test_landscape_book_is_not_split(tmp_path):
    left = [(60, 400, "Left words")]
    assert wide(tmp_path / "a.pdf", [WIDE] * 4, [left] * 4) == []
    # The same pages behind a half-width cover are double pages.
    assert wide(tmp_path / "b.pdf", [PAGE] + [WIDE] * 3, [left] * 4) == [2, 3, 4]


def test_foldouts_are_not_split(tmp_path):
    sizes = [PAGE] * 4 + [WIDE] * 2
    assert wide(tmp_path / "a.pdf", sizes, [SIDES[:1]] * 4 + [SIDES] * 2) == []


def test_line_with_space_at_middle_is_not_split(tmp_path):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    start = 420 - stringWidth("The lighthouse", "Helvetica", 20) - 2.5
    line = [(start, 300, "The lighthouse stood")]
    lines = [SIDES[:1], SIDES, line, SIDES, SIDES]
    assert wide(tmp_path / "a.pdf", [PAGE] + [WIDE] * 4, lines) == [2, 4, 5]


def test_wide_comic_keeps_panels(tmp_path):
    from reportlab.pdfgen.canvas import Canvas

    path = tmp_path / "comic.pdf"
    c = Canvas(str(path), pagesize=PAGE)
    c.setTitle("The Sounding Line")
    c.setAuthor("Manupub Samples")
    c.drawString(40, 400, "Cover")
    c.showPage()
    for _ in range(3):
        c.setPageSize(WIDE)
        for x in (20, 430):
            for y in (20, 290):
                c.setFillColorRGB(0.2, 0.4, 0.5)
                c.rect(x, y, 390, 250, fill=1, stroke=0)
        c.showPage()
    c.save()
    with open_pdf(path, language="en") as (pdf, _, _, meta):
        plan = advanced.analyze_fixed(pdf)
        stats, _ = advanced.build(pdf, meta, tmp_path / "c.epub", 144, None, plan)
    assert [entry["page"] for entry in stats["panels"]] == [2, 3, 4]
    assert stats["splitPages"] == []


def test_suspected_panels_do_not_stop_splitting(tmp_path):
    src = tmp_path / "spreads.pdf"
    spreads(src)
    with open_pdf(src, language="en") as (pdf, _, _, meta):
        plan = {**advanced.analyze_fixed(pdf), "panelPages": [2, 3]}
        stats, _ = advanced.build(pdf, meta, tmp_path / "s.epub", 144, None, plan)
    assert stats["splitPages"] == [2, 3]


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_split_export_is_valid(tmp_path):
    src = tmp_path / "spreads.pdf"
    spreads(src)
    report = fixed(src, src.with_suffix(".epub"), language="en")
    assert report["checks"][-1]["messages"] == []
    assert report["advancedLayout"]["splitPages"] == [2, 3]
    # The author can keep each double page on one wide page.
    dest = tmp_path / "whole.epub"
    report = fixed(src, dest, language="en", page_view="spreads")
    assert report["epubcheck"] == "passed"
    assert report["advancedLayout"]["splitPages"] == []
    with ZipFile(dest) as z:
        opf = ET.fromstring(z.read("EPUB/content.opf"))
    assert opf.findtext(".//{*}meta[@property='rendition:spread']") == "none"
    assert len(opf.findall(".//{*}itemref")) == 3


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_whole_picture_spreads_need_no_layers(tmp_path):
    from reportlab.pdfgen.canvas import Canvas

    src = tmp_path / "scan.pdf"
    c = Canvas(str(src))
    c.setTitle("The Sounding Line")
    c.setAuthor("Manupub Samples")
    art = ImageReader(Image.effect_noise((84, 56), 40).convert("RGB"))
    for size in (PAGE, WIDE, WIDE):
        c.setPageSize(size)
        c.drawImage(art, 0, 0, *size)
        c.showPage()
    c.save()
    report = fixed(src, tmp_path / "split.epub", language="en")
    assert report["advancedLayout"]["splitPages"] == [2, 3]
    report = fixed(src, tmp_path / "s.epub", language="en", page_view="spreads")
    assert report["fixedEngine"] == "image"
    assert not any("layered" in text for text in report["warnings"])


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_checked_export(illustrated):
    dest = illustrated.with_suffix(".epub")
    report = fixed(
        illustrated,
        dest,
        language="en",
    )
    assert report["epubcheck"] == "passed"
    assert report["fixedEngine"] == "advanced"
    assert report["checks"][-1]["messages"] == []
    assert report["advancedLayout"]["panelCount"] == 4


@pytest.mark.skipif(not os.getenv("CHROMIUM_PATH"), reason="Chromium required")
def test_viewer(illustrated, tmp_path):
    from playwright.sync_api import sync_playwright

    path, _, _ = make(illustrated)
    with ZipFile(path) as z:
        z.extractall(tmp_path)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ["CHROMIUM_PATH"]
        )
        tab = browser.new_page(viewport={"width": 840, "height": 1120})
        with advanced.pdfium.PdfDocument(illustrated) as pdf:
            for i in range(4):
                tab.goto((tmp_path / "EPUB" / f"page-{i + 1}.xhtml").as_uri())
                tab.evaluate("document.fonts.ready")
                if i == 0:
                    assert tab.locator("text").text_content() == "The Café"
                    assert tab.evaluate(
                        "Array.from(document.fonts).some(f=>f.status==='loaded')"
                    )
                actual = Image.open(BytesIO(tab.screenshot())).convert("RGB")
                expected = layers.raster(pdf[i], 2)
                assert (
                    max(ImageStat.Stat(ImageChops.difference(expected, actual)).mean)
                    < 1.0
                )
                if i == 1:
                    tab.locator(".panel").first.click()
                    assert tab.locator("svg").bounding_box()["width"] > 1500
                    tab.locator(".return:visible").click()
                    assert tab.locator("svg").bounding_box()["width"] == 840
        browser.close()


@pytest.mark.skipif(not os.getenv("CHROMIUM_PATH"), reason="Chromium required")
def test_shapes_in_viewer(lettering, tmp_path):
    from playwright.sync_api import sync_playwright

    path, _, _ = make(lettering)
    with ZipFile(path) as z:
        z.extractall(tmp_path)
    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(
            executable_path=os.environ["CHROMIUM_PATH"]
        )
        tab = browser.new_page(viewport={"width": 840, "height": 1120})
        with advanced.pdfium.PdfDocument(lettering) as pdf:
            for i in range(2):
                tab.goto((tmp_path / "EPUB" / f"page-{i + 1}.xhtml").as_uri())
                actual = Image.open(BytesIO(tab.screenshot())).convert("RGB")
                assert layers.same_ink(layers.raster(pdf[i], 2), actual)
        browser.close()


@pytest.mark.skipif(
    os.getenv("MANUPUB_TEST_ADVANCED_WEB") != "1",
    reason="Requires a freshly built web export and the local service stack",
)
def test_advanced_web(illustrated):
    import time

    from playwright.sync_api import Error as BrowserError
    from playwright.sync_api import expect, sync_playwright

    from examples.qualify_jobs import service

    with service(web=True) as (origin, *_), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        tab = browser.new_page(
            ignore_https_errors=True, viewport={"width": 390, "height": 844}
        )
        errors = []
        tab.on("pageerror", lambda exc: errors.append(str(exc)))

        def click(label):
            tab.get_by_role("button", name=label, exact=True).click(timeout=12000)

        for _ in range(60):
            try:
                tab.goto(origin)
                break
            except BrowserError:
                time.sleep(0.1)
        tab.locator("#browse").set_input_files(illustrated)
        click("Upload File")
        fixed_choice = tab.locator("[role=radio][value=preserve_layout]")
        expect(fixed_choice).to_be_visible(timeout=60000)
        expect(fixed_choice).to_be_checked()
        expect(tab.get_by_text("Use advanced fixed layout")).to_have_count(0)
        expect(tab.get_by_label("Page Spreads")).to_have_count(0)
        expect(tab.get_by_text("Add tap-to-zoom comic panels")).to_have_count(0)
        for width in (390, 1440):
            tab.set_viewport_size({"width": width, "height": 844})
            assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
        click("Review Details")
        tab.locator("input[name=title]").fill("The Café")
        tab.locator("input[name=author]").fill("Manupub Samples")
        click("Convert to EPUB")
        expect(tab.locator("main")).to_contain_text(
            "4 comic panel links", timeout=60000
        )
        expect(tab.locator(".pager [role=status]")).to_have_text(
            "Page 1 of 4", timeout=15000
        )
        tab.set_viewport_size({"width": 390, "height": 844})
        assert tab.evaluate("document.documentElement.scrollWidth <= innerWidth")
        with tab.expect_download() as transfer:
            click("Download EPUB")
        with ZipFile(transfer.value.path()) as z:
            assert b"page-spread-" not in z.read("EPUB/content.opf")
            assert b"Zoom to panel 4" in z.read("EPUB/page-2.xhtml")
            assert b"font-family:face" in z.read("EPUB/page-1.xhtml")
        assert not errors
        browser.close()
