"""Run the conversion checks that the changed files call for.

python tools/check.py          check uncommitted changes
python tools/check.py --list   show the choice without running it
python tools/check.py --all    run the whole Python suite, once
"""

import argparse
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
TESTS = {
    "word": "ai chapters conversion_fidelity draft formatting_audit word_*",
    "pdf": "advanced_fixed conversion_fidelity formatting_audit layouts pdf pdf_*",
    "book": "chapters engine epub_source google_fonts layouts markup pages phases",
    "jobs": "jobs",
}
# First match wins. Anything else in backend/ is shared and runs every area.
AREAS = [
    ("backend/api/", ["jobs"]),
    ("backend/jobs/", ["jobs"]),
    ("backend/workers/", ["jobs"]),
    ("backend/pdf/", ["pdf"]),
    ("backend/ai/", ["word"]),
    ("backend/word", ["word"]),
    ("backend/doc_text.py", ["word"]),
    ("backend/fonts/", ["book"]),
    ("backend/templates/", ["book"]),
    ("backend/google_fonts.py", ["book"]),
    ("backend/epub_source.py", ["book"]),
    ("backend/pages.py", ["book"]),
    ("backend/", list(TESTS)),
]


def choose(paths, root=ROOT):
    """Test files for the changed paths. Interface and wording changes need none."""
    chosen = set()
    for path in paths:
        if path.startswith("tests/regressions/"):
            chosen.add("tests/test_regressions.py")
        elif path.startswith("tests/fixtures/"):
            chosen |= expand(["word"], root)
        elif path.startswith("tests/test_") and (root / path).is_file():
            chosen.add(path)
        else:
            areas = next((a for start, a in AREAS if path.startswith(start)), [])
            if areas:
                chosen |= expand(areas, root) | {"tests/test_regressions.py"}
    return sorted(chosen)


def expand(areas, root):
    return {
        p.relative_to(root).as_posix()
        for area in areas
        for name in TESTS[area].split()
        for p in (root / "tests").glob(f"test_{name}.py")
    }


def changed():
    def git(*args):
        command = ["git", *args, "-z"]
        done = subprocess.run(command, cwd=ROOT, capture_output=True, check=True)
        return done.stdout.decode().split("\0")

    tracked = git("diff", "--name-only", "--no-renames", "HEAD")
    return [p for p in tracked + git("ls-files", "-o", "--exclude-standard") if p]


def environment():
    """Use the tools unpacked in .tools unless the caller configured others."""
    env, tools = os.environ.copy(), ROOT / ".tools"
    for name, pattern in (
        ("EPUBCHECK_JAR", "checker/*/epubcheck.jar"),
        ("MANUPUB_TEST_REDIS", "redis/*/redis-server.exe"),
        ("JAVA_HOME", "jdk/*/"),
    ):
        if not env.get(name) and (found := next(tools.glob(pattern), None)):
            env[name] = str(found)
    if env.get("JAVA_HOME"):
        env["PATH"] = str(Path(env["JAVA_HOME"]) / "bin") + os.pathsep + env["PATH"]
    chrome = Path("C:/Program Files/Google/Chrome/Application/chrome.exe")
    if not env.get("CHROMIUM_PATH") and chrome.is_file():
        env["CHROMIUM_PATH"] = str(chrome)
    return env


def main():
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--all", action="store_true", help="run the whole Python suite")
    p.add_argument("--list", action="store_true", help="only show the chosen tests")
    a = p.parse_args()
    tests = ["tests"] if a.all else choose(changed())
    if not tests:
        print("No conversion files changed. No tests needed.")
        return 0
    print("Checks:", *tests, sep="\n  ", flush=True)
    if a.list:
        return 0
    env = environment()
    if not Path(env.get("EPUBCHECK_JAR", "")).is_file():
        print("Set EPUBCHECK_JAR first. Without it the EPUB checks would be skipped.")
        return 2
    # One process: parallel suites exhaust the memory of the development PC.
    command = [sys.executable, "-m", "pytest", "-q", "-rs", *tests]
    return subprocess.run(command, cwd=ROOT, env=env, check=False).returncode


if __name__ == "__main__":
    sys.exit(main())
