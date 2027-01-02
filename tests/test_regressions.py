"""Every conversion failure worth remembering, one data file each in tests/regressions."""

import json
import os
from pathlib import Path
from zipfile import ZipFile

import pytest
from docx import Document
from lxml import etree as ET

from backend.chapters import preserve_structure
from backend.epub import convert
from backend.pdf.conversion import convert_pdf
from backend.source_check import attach
from backend.word import extract
from backend.word_structure import prepare
from examples.pdf_samples import canvas

CASES = sorted((Path(__file__).parent / "regressions").glob("*.json"))
KEYS = {
    "docx": {"problem", "source", "paragraphs", "expect"},
    "pdf": {"problem", "source", "pages", "options", "expect"},
}


def load(path):
    """Reject unknown keys, so a misspelled expectation cannot pass unnoticed."""
    case = json.loads(path.read_text(encoding="utf-8"))
    assert not case.keys() - KEYS[case["source"]]
    assert not case["expect"].keys() - {"text", "toc"}
    assert case["problem"].strip() and case["expect"]["text"]
    return case


def write_docx(case, path):
    d = Document()
    for item in case["paragraphs"]:
        assert not item.keys() - {"text", "style", "bold", "italic", "page_break"}
        p = d.add_paragraph(style=item.get("style"))
        run = p.add_run(item["text"])
        run.bold, run.italic = item.get("bold"), item.get("italic")
        p.paragraph_format.page_break_before = item.get("page_break")
    d.save(path)


def write_pdf(case, path):
    c = canvas(path)
    for page in case["pages"]:
        for x, y, text, *size in page:
            c.setFont("Helvetica", size[0] if size else 12)
            c.drawString(x, y, text)
        c.showPage()
    c.save()


def run(case, design, folder):
    source, output = folder / f"book.{case['source']}", folder / "book.epub"
    details = {"language": "en", "title": "Regression", "author": "Manupub Samples"}
    if case["source"] == "pdf":
        write_pdf(case, source)
        options = case.get("options", {})
        report = convert_pdf(source, design, output, auto=False, **options, **details)
        assert report["layout"] == "reflowable"
        return output, report
    write_docx(case, source)
    book = extract(source, **details)
    if design == "preserve":
        book = preserve_structure(book, prepare(book)[0])
    report = convert(book, design, output, auto=False)
    attach(report, source, book, output)
    return output, report


def read(path):
    """Words in reading order and contents labels, read without the converter's code."""
    with ZipFile(path) as z:
        container = ET.fromstring(z.read("META-INF/container.xml"))
        package = container.find(".//{*}rootfile").get("full-path")
        root = package.rpartition("/")[0]
        root += "/" if root else ""
        opf = ET.fromstring(z.read(package))
        items = {i.get("id"): i for i in opf.iterfind(".//{*}manifest/{*}item")}
        words = []
        for ref in opf.iterfind(".//{*}spine/{*}itemref"):
            item = items[ref.get("idref")]
            if "nav" in (item.get("properties") or "").split():
                continue
            body = ET.fromstring(z.read(root + item.get("href"))).find("{*}body")
            words += " ".join(body.itertext()).split()
        nav = ET.fromstring(z.read(root + "nav.xhtml")).find(".//{*}nav")
        labels = [" ".join("".join(a.itertext()).split()) for a in nav.iter("{*}a")]
    return words, labels


def test_cases_exist():
    assert CASES


@pytest.mark.skipif(not os.getenv("EPUBCHECK_JAR"), reason="EPUBCheck required")
@pytest.mark.parametrize("design", ["preserve", "fiction-hearth"])
@pytest.mark.parametrize("path", CASES, ids=lambda p: p.stem)
def test_regression(tmp_path, path, design):
    case = load(path)
    output, report = run(case, design, tmp_path)
    assert report["checks"][-1]["passed"]
    words, labels = read(output)
    assert words == " ".join(case["expect"]["text"]).split(), case["problem"]
    if "toc" in case["expect"]:
        assert labels == case["expect"]["toc"], case["problem"]
