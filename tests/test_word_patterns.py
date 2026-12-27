"""Synthetic Word evidence and user corrections from analysis to export."""

import json
from hashlib import sha256

import pytest
from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt

from backend.chapters import word_outline, word_overrides
from backend.word import extract
from backend.word_patterns import policy
from backend.word_structure import prepare
from examples.word_benchmark import Results, labeled, metrics

PROSE = "We left the harbour together as the sun was setting. "


def analyze(doc, folder):
    path = folder / "sample.docx"
    doc.save(path)
    source = extract(path, language="en", title="Tide", author="Lee")
    original = source.model_dump_json()
    rows, findings = [], []
    result, _ = prepare(source, rows=rows, findings=findings)
    assert source.model_dump_json() == original
    assert [b.runs for b in source.blocks()] == [b.runs for b in result.blocks()]
    return source, result, rows, {f["code"]: f for f in findings}


def display(d, value):
    p = d.add_paragraph(value)
    p.alignment = 1
    p.runs[0].font.size = Pt(18)
    p.runs[0].bold = True


def test_learn_from_chapters_not_short_asides(tmp_path):
    d = Document()
    for i in (1, 2):
        display(d, f"Chapter {i}")
        d.add_paragraph(PROSE * 5)
    display(d, "a short aside")
    d.add_paragraph(PROSE)
    display(d, "turning around")
    d.add_paragraph(PROSE * 4)
    source, result, rows, _ = analyze(d, tmp_path)
    assert [n.label for n in result.toc] == ["Chapter 1", "Chapter 2", "turning around"]
    assert rows[-2]["candidate"]["pattern"] == "chapter_style"
    assert rows[-4]["candidate"]["action"] == "keep"
    assert rows[-1]["role"] == "opening-paragraph"
    corrected, _ = prepare(source, overrides={rows[-2]["id"]: "body-paragraph"})
    assert len(corrected.toc) == 2


def test_distinctive_repeated_display_without_numbering(tmp_path):
    d = Document()
    for word in ("winter", "spring", "summer", "autumn"):
        display(d, word)
        d.add_paragraph(PROSE * 4)
    _, result, rows, _ = analyze(d, tmp_path)
    assert len(result.toc) == 4
    assert rows[0]["candidate"]["pattern"] == "repeated_display"


def contents(labels):
    d = Document()
    d.add_paragraph("Contents")
    for j, label in enumerate(labels):
        d.add_paragraph(f"{label} .... {j + 1}")
    return d


def test_crosscheck_order_and_duplicates(tmp_path):
    d = contents(["The Harbour", "High Water", "The Landing", "Index", "Echo"])
    d.add_heading("The Harbour", 1).paragraph_format.page_break_before = True
    d.add_paragraph(PROSE)
    d.add_paragraph("high water")
    d.add_paragraph(PROSE)
    d.add_heading("The Landing", 1)
    d.add_paragraph(PROSE)
    for _ in range(2):
        d.add_paragraph("Echo", "Heading 2")
    _, result, rows, issues = analyze(d, tmp_path)
    assert any(n.label == "high water" for n in result.toc)
    assert "contents_missing" in issues and "contents_ambiguous" in issues
    assert sum(r["role"] == "toc-entry" for r in rows) == 5
    assert all("Harbour" not in f["message"] for f in issues.values())


def test_out_of_order_contents_are_advisory(tmp_path):
    d = contents(["South", "North"])
    d.add_heading("North", 1).paragraph_format.page_break_before = True
    d.add_paragraph(PROSE)
    d.add_paragraph("south")
    d.add_paragraph(PROSE)
    _, result, _, issues = analyze(d, tmp_path)
    assert "contents_order" in issues
    assert "south" not in [i.label for i in result.toc]


def test_subordinate_contents_do_not_start_chapters(tmp_path):
    d = contents(["South", "Low water", "North"])
    d.paragraphs[2].style = d.styles.add_style("TOC 2", WD_STYLE_TYPE.PARAGRAPH)
    d.add_heading("South", 1).paragraph_format.page_break_before = True
    d.add_paragraph(PROSE)
    d.add_paragraph("low water")
    d.add_paragraph(PROSE)
    d.add_heading("North", 1)
    d.add_paragraph(PROSE)
    _, result, rows, _ = analyze(d, tmp_path)
    assert "low water" not in [i.label for i in result.toc]
    assert "candidate" not in next(r for r in rows if r["excerpt"] == "low water")


def test_opt_in_contents_candidate(tmp_path):
    d = contents(["Low water"])
    d.add_paragraph("low water").paragraph_format.page_break_before = True
    d.add_paragraph(PROSE)
    source, result, rows, issues = analyze(d, tmp_path)
    offered = word_outline(rows, result.toc)
    candidate = next(r for r in offered if r.get("reviewReason"))
    assert candidate["label"] == "low water" and not candidate["detected"]
    assert "chapter_review" in issues
    corrected, _ = prepare(
        source, overrides=word_overrides(rows, {candidate["id"]: True})
    )
    assert corrected.toc[-1].label == "low water"


def test_anomalies_are_advisory(tmp_path):
    d = Document()
    for j, title in enumerate(("Chapter 1", "Chapter 3", "Chapter 3", "Chapter 4")):
        heading = d.add_heading(title, 1)
        if j == 1:
            heading.alignment = 1
            d.add_heading("Detail", 3)
        d.add_paragraph(PROSE)
        if j != 3:
            for k in range(5):
                p = d.add_paragraph(PROSE * 3)
                if j == 1 and k == 4:
                    p.paragraph_format.first_line_indent = Pt(18)
    d.add_page_break()
    d.add_page_break()
    d.add_paragraph("The end.")
    _, result, _, issues = analyze(d, tmp_path)
    assert set(issues) >= {
        "chapter_duplicate",
        "chapter_gap",
        "level_jump",
        "indent_change",
        "chapter_style_change",
        "chapter_length",
        "extra_break",
    }
    assert [n.label for n in result.toc] == [
        "Chapter 1",
        "Chapter 3",
        "Chapter 3",
        "Chapter 4",
    ]


def test_thresholds_and_false_positives(tmp_path):
    assert [policy(x) for x in (None, 0.69, 0.70, 0.849, 0.85, 0.949, 0.95)] == [
        "keep",
        "keep",
        "suggest",
        "suggest",
        "apply_review",
        "apply_review",
        "apply",
    ]
    assert metrics(1, 2, 4)["f1"] == 0.3333
    d = Document()
    d.add_heading("Chapter One", 1)
    d.add_paragraph(PROSE)
    source, _, _, _ = analyze(d, tmp_path)
    scores = Results()
    scores.add(
        {"roles": ["chapter-title", "opening-paragraph"], "chapters": [0]}, source
    )
    scores.add({"roles": ["quote", "body-paragraph"], "chapters": []}, source)
    report = scores.report()
    assert report["exactBooks"] == 1
    assert report["chapterBoundaries"]["precision"] == 0.5
    assert report["chapterBoundaries"]["recall"] == 1
    assert report["blockAccuracy"] == 0.5


def test_external_reference_and_source_checks(tmp_path):
    d = Document()
    d.add_heading("Chapter One", 1)
    d.add_paragraph(PROSE)
    path = tmp_path / "book.docx"
    d.save(path)
    truth = {
        "file": path.name,
        "sha256": sha256(path.read_bytes()).hexdigest(),
        "roles": ["chapter-title", "opening-paragraph"],
        "lines": ["Chapter One", PROSE],
        "chapters": [0],
    }
    manifest = tmp_path / "book.json"
    manifest.write_text(json.dumps(truth), encoding="utf8")
    [(local, reference)] = labeled("evaluation", None, tmp_path)
    scores = Results()
    book = extract(local, language="en")
    scores.add(reference, book)
    assert scores.report()["exactBooks"] == 1
    with pytest.raises(ValueError, match="Input text"):
        scores.add(dict(reference, lines=["Missing text"]), book)
    with pytest.raises(ValueError, match="Chapter index"):
        scores.add(dict(reference, chapters=[2]), book)
    d.add_paragraph("Later edit")
    d.save(path)
    with pytest.raises(ValueError, match="Stale"):
        list(labeled("evaluation", None, tmp_path))
