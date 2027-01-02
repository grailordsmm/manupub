"""The choice of tests for a change."""

from tools.check import ROOT, TESTS, choose, expand


def test_interface_and_wording_need_no_tests():
    assert choose(["apps/web/app/page.tsx", "specs/TESTING.md", "README.md"]) == []


def test_areas():
    word = choose(["backend/word_styles.py"])
    assert "tests/test_word_styles.py" in word and "tests/test_pdf.py" not in word
    pdf = choose(["backend/pdf/reflow.py"])
    assert "tests/test_pdf.py" in pdf and "tests/test_word_styles.py" not in pdf
    shared = choose(["backend/epub.py"])
    assert set(word) | set(pdf) | {"tests/test_jobs.py"} <= set(shared)
    for chosen in (word, pdf, shared):
        assert "tests/test_regressions.py" in chosen


def test_changed_tests_and_cases():
    assert choose(["tests/regressions/new.json"]) == ["tests/test_regressions.py"]
    assert choose(["tests/test_pdf.py", "tests/test_gone.py"]) == ["tests/test_pdf.py"]


def test_every_name_finds_a_file():
    for names in TESTS.values():
        for name in names.split():
            assert list((ROOT / "tests").glob(f"test_{name}.py")), name
    assert expand(["jobs"], ROOT) == {"tests/test_jobs.py"}
