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
    previews = []
    result = fixed(src, dest, language="en", preview_pages=previews)
    assert result["fixedEngine"] == "image" and result["textPages"] == 1
    assert previews == []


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
            pdf, meta, dest, 144, None, advanced.analyze_fixed(pdf), None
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
    assert [entry["page"] for entry in stats["fallbackPages"]] == [1, 2]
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


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
def test_checked_export(illustrated):
    previews = []
    dest = illustrated.with_suffix(".epub")
    report = fixed(
        illustrated,
        dest,
        language="en",
        preview_pages=previews,
    )
    assert report["epubcheck"] == "passed"
    assert report["fixedEngine"] == "advanced"
    assert report["checks"][-1]["messages"] == []
    assert report["advancedLayout"]["panelCount"] == 4
    assert len(previews) == 4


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


@pytest.mark.skipif(
    os.getenv("BOOKHIIV_TEST_ADVANCED_WEB") != "1",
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
        tab.locator("input[name=author]").fill("BookHiiv Samples")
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
