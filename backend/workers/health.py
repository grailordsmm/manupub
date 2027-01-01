"""Worker readiness is published only after a real synthetic EPUBCheck run."""

import os
import sys
import threading
from pathlib import Path
from tempfile import TemporaryDirectory

from docx import Document

from .. import epub, quality, word


def smoke(folder):
    root = Path(folder)
    source = root / "probe.docx"
    book = root / "probe.epub"
    doc = Document()
    doc.add_heading("Chapter One", level=1)
    doc.add_paragraph("Synthetic readiness check.")
    doc.save(source)
    epub.build(
        word.extract(source, language="en", title="Probe", author="Manupub"),
        "fiction-hearth",
        book,
    )
    if not quality.validate(book, root)["passed"]:
        raise RuntimeError("EPUBCheck smoke failed")


def probe(name):
    """Prove the converter runs in the same sandbox as a visitor's file."""
    with TemporaryDirectory() as folder:
        if os.getenv("MANUPUB_PROFILE") != "production":
            if (
                os.name != "nt"
                or not (Path(os.environ["MANUPUB_RUNTIME"]) / "python.exe").is_file()
            ):
                raise RuntimeError("Staging sandbox unavailable")
            smoke(folder)
            return
        from .linux import run

        work = Path(folder) / "probe"
        work.mkdir()
        if run(work, "backend.workers.health", name):
            raise RuntimeError("Sandbox smoke failed")


def heartbeat(store, name):
    from redis.exceptions import RedisError

    probe(name)

    def pulse():
        while True:
            try:
                store.db.set("mp:" + name, os.getpid(), ex=12)
            except RedisError:
                pass
            threading.Event().wait(3)

    threading.Thread(target=pulse, daemon=True).start()


if __name__ == "__main__":
    if sys.argv[2:] == ["heavy"]:
        import docling_parse  # noqa: F401
        import tesserocr  # noqa: F401

        from ..pdf import fixed, reflow  # noqa: F401

        data = Path(__file__).resolve().parents[2] / ".tools" / "tessdata"
        if not (data / "eng.traineddata").is_file():
            raise RuntimeError("OCR data missing")
    smoke(sys.argv[1])
