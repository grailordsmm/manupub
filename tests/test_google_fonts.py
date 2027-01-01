"""Template fonts and the bundled Google Fonts choices."""

import json
import os
import re
from collections import Counter
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx import Document
from fontTools.ttLib import TTFont

from backend import google_fonts
from backend.epub import DESIGNS, build, compare, convert, css, preview_css
from backend.word import extract
from backend.word_structure import prepare
from backend.workers.engine import preview
from examples.template_samples import manuscript, story

SAFE = {
    *("Georgia", "Times New Roman", "Times", "Palatino Linotype", "Palatino"),
    *("Book Antiqua", "Arial", "Helvetica", "Tahoma", "Verdana", "Trebuchet MS"),
    *("serif", "sans-serif"),
}
CHOICES = {
    "title": "great-vibes",
    "subtitle": "lato",
    "author": "cinzel",
    "headings": "playfair-display",
    "body": "eb-garamond",
}


@pytest.fixture
def book(tmp_path):
    source = tmp_path / "book.docx"
    manuscript(source, story("romance"))
    return prepare(extract(source, language="en"))[0]


def test_templates_name_a_bundled_font_and_web_safe_fallbacks():
    for path in Path("backend/templates").rglob("*.css"):
        for stack in re.findall(r"font-family:\s*([^;}]+)", path.read_text("utf8")):
            names = [n.strip(' "') for n in stack.split(",")]
            if names != ["serif"]:
                assert names.pop(0) in google_fonts.NAMES, path
            assert set(names) <= SAFE, path
            assert names[-1] in ("serif", "sans-serif"), path


def test_bundled_fonts_are_complete():
    web = json.loads(Path("apps/web/app/fonts.json").read_text("utf8"))
    assert Counter(f["kind"] for f in web) == {
        "serif": 12,
        "sans-serif": 12,
        "display": 12,
        "script": 12,
    }
    assert len(google_fonts.NAMES) == 48
    assert web == [
        {k: f[k] for k in ("id", "name", "kind", "body")}
        for f in google_fonts.CATALOG.values()
    ]
    for key, family in google_fonts.CATALOG.items():
        assert key + ".ttf" in family["files"]
        assert family["body"] == (len(family["files"]) == 4)
        assert family["body"] == (family["kind"] in {"serif", "sans-serif"})
        license_text = (google_fonts.FOLDER / key / "OFL.txt").read_text("utf8")
        assert "SIL OPEN FONT LICENSE Version 1.1" in license_text
        for file in family["files"]:
            font = TTFont(BytesIO(google_fonts.read(key, file)), lazy=True)
            assert "fvar" not in font and font["OS/2"].fsType == 0
            assert {*map(ord, "AZaz09’“”—é")} <= set(font.getBestCmap())


@pytest.mark.parametrize("design", DESIGNS)
def test_choices_reach_every_design(design, book, tmp_path):
    path = tmp_path / "book.epub"
    build(book, design, path, CHOICES)
    compare(book, path, design, CHOICES)
    with pytest.raises(ValueError):
        compare(book, path, design)
    with ZipFile(path) as z:
        fonts = {n for n in z.namelist() if n.startswith("EPUB/fonts/")}
        html = preview(path, preview_css(design, z.read("EPUB/style.css").decode()))
    assert len(fonts) == 1 + 4 + 2 + 4 + 4
    assert html.count('url("/api/fonts/') == len(fonts)
    assert 'url("fonts/' not in html
    if not os.getenv("CHROMIUM_PATH"):
        pytest.skip("Set CHROMIUM_PATH for rendered font checks")
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.environ["CHROMIUM_PATH"])
        page = browser.new_page()
        page.route(
            "**/api/fonts/*",
            lambda route: route.fulfill(
                body=google_fonts.read(
                    google_fonts.FILES[(file := route.request.url.split("/")[-1])], file
                ),
                headers={"Access-Control-Allow-Origin": "*"},
                content_type="font/ttf",
            ),
        )
        page.route(
            "**/preview", lambda r: r.fulfill(body=html, content_type="text/html")
        )
        page.goto("http://book.test/preview")
        # Some chapter openings move or omit the ornament. The book title keeps it.
        assert page.locator(".book-title").first.evaluate(
            """async el => {
              const style = getComputedStyle(el, "::after");
              const img = new Image();
              img.src = style.backgroundImage.slice(5, -2);
              await img.decode();
              return style.content === '""' && img.naturalWidth === 180;
            }"""
        )
        for selector, pseudo, name in (
            (".book-title", None, "Great Vibes"),
            (".subtitle", None, "Lato"),
            (".author-name", None, "Cinzel"),
            ("h1", None, "Playfair Display"),
            (".chapter-number", None, "Playfair Display"),
            (".chapter-subtitle", None, "Playfair Display"),
            (".dedication", None, "EB Garamond"),
            (".opening-paragraph", None, "EB Garamond"),
            (".opening-paragraph", "::first-line", "EB Garamond"),
        ):
            shown = page.locator(selector).first.evaluate(
                "(el, p) => getComputedStyle(el, p).fontFamily", pseudo
            )
            assert shown.startswith((f'"{name}"', name)), (selector, pseudo, shown)
        assert page.evaluate(
            "Promise.all([...document.fonts].map(f => f.load())).then(f => f.length)"
        ) == len(fonts)
        browser.close()


@pytest.mark.parametrize("design", DESIGNS)
def test_templates_embed_the_fonts_they_use(design, book, tmp_path):
    path = tmp_path / "book.epub"
    build(book, design, path)
    compare(book, path, design)
    with ZipFile(path) as z:
        rules = z.read("EPUB/style.css").decode()
        fonts = {n for n in z.namelist() if n.startswith("EPUB/fonts/")}
    named = google_fonts.families(rules)
    assert named and fonts == {
        f"EPUB/fonts/{file}"
        for key in named
        for file in google_fonts.CATALOG[key]["files"]
    }
    assert rules.count("@font-face") == len(fonts)


def test_partial_and_unknown_choices(book):
    plain = css(book, "fiction-hearth")
    assert css(book, "fiction-hearth", fonts=dict.fromkeys(CHOICES)) == plain
    partial = css(book, "fiction-hearth", fonts={"title": "lora"})
    assert google_fonts.families(partial) == [
        "lora",
        "eb-garamond",
        "libre-baskerville",
    ]
    for wrong in ({"body": "cinzel"}, {"title": "../x"}, {"footer": "lora"}):
        with pytest.raises(ValueError):
            css(book, "fiction-hearth", fonts=wrong)
    with pytest.raises(ValueError):
        css(book, "preserve", fonts={"title": "lora"})


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize(
    "fonts",
    [
        CHOICES,
        {
            "title": "bodoni-moda",
            "subtitle": "alegreya",
            "author": "sacramento",
            "headings": "unbounded",
            "body": "figtree",
        },
    ],
)
def test_embedded_fonts_pass_epubcheck(tmp_path, fonts):
    doc = Document()
    doc.add_heading("Chapter 1", 1)
    doc.add_paragraph("The tide turned.")
    doc.save(tmp_path / "a.docx")
    source = extract(tmp_path / "a.docx", title="Tide", author="Lee", language="en")
    report = convert(source, "fiction-hearth", tmp_path / "a.epub", fonts=fonts)
    assert report["epubcheck"] == "passed"
    assert report["fonts"] == fonts
    assert not report["checks"][-1]["messages"]
