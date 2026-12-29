"""Build a disposable read-only runtime for the Windows staging converter."""

import ctypes as c
import msvcrt
import os
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from ctypes import wintypes as w
from pathlib import Path

# Also found when this file runs directly as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from tools import sandbox_checker

# Imported directly by the converter.
WORD = (
    "docx",
    "lxml",
    "PIL",
    "pydantic",
    "pydantic_core",
    "annotated_types",
    "typing_inspection",
)
PDF = (
    "docling_parse",
    "pypdf",
    "pypdfium2",
    "pypdfium2_cfg",
    "pypdfium2_raw",
    "fontTools",
    "spellchecker",
    "tesserocr",
    "tesserocr.libs",
)
# docling_parse reads its page types from docling_core, which loads these on import.
DOCLING = (
    "docling_core",
    "numpy",
    "numpy.libs",
    "pandas",
    "pandas.libs",
    "dateutil",
    "tzdata",
    "pydantic_settings",
    "dotenv",
    "yaml",
    "tabulate",
)


def load(path):
    """Map a native file as Windows does to load it, without running its code."""
    kernel = c.WinDLL("kernel32", use_last_error=True)
    kernel.CreateFileMappingW.restype = w.HANDLE
    kernel.CreateFileMappingW.argtypes = [
        w.HANDLE,
        c.c_void_p,
        w.DWORD,
        w.DWORD,
        w.DWORD,
        w.LPCWSTR,
    ]
    kernel.CloseHandle.argtypes = [w.HANDLE]
    with path.open("rb") as f:
        # Read-only executable image.
        view = kernel.CreateFileMappingW(
            msvcrt.get_osfhandle(f.fileno()), None, 0x1000002, 0, 0, None
        )
        if not view:
            raise c.WinError(c.get_last_error())
        kernel.CloseHandle(view)


def warm(root):
    """Finish the slow first load of every native file before any job runs.

    Windows can hold a newly copied file for about 25 seconds on first load.
    One after another, the PDF libraries would outlast the job time limit.
    The waits use no processor time, so every file waits at once.
    """
    files = [p for p in root.rglob("*") if p.suffix in (".dll", ".pyd", ".exe")]
    with ThreadPoolExecutor(len(files)) as pool:
        list(pool.map(load, files))


def prepare(target):
    root = Path(target).resolve()
    root.mkdir()
    base = Path(sys.base_prefix)
    for pattern in ("python.exe", "*.dll"):
        for p in base.glob(pattern):
            shutil.copy(p, root)
    for name in ("DLLs", "Lib"):
        shutil.copytree(
            base / name,
            root / name,
            ignore=shutil.ignore_patterns(
                "site-packages", "__pycache__", "test", "idlelib", "ensurepip"
            ),
        )
    site = Path(sys.prefix) / "Lib/site-packages"
    for name in WORD + PDF + DOCLING:
        shutil.copytree(
            site / name,
            root / "Lib/site-packages" / name,
            ignore=shutil.ignore_patterns("__pycache__"),
        )
    shutil.copy(site / "typing_extensions.py", root / "Lib/site-packages")
    shutil.copytree(
        "backend",
        root / "backend",
        ignore=shutil.ignore_patterns("__pycache__", "api", "jobs"),
    )
    # The OCR module looks here when BOOKHIIV_TESSDATA is unset, as in the sandbox.
    data = Path(os.getenv("BOOKHIIV_TESSDATA", ".tools/tessdata"))
    models = sorted(data.glob("*.traineddata"))
    if not models:
        raise FileNotFoundError("Run tools/install_ocr.py to add OCR language data")
    (root / ".tools/tessdata").mkdir(parents=True)
    for model in models:
        shutil.copy(model, root / ".tools/tessdata")
    jar = Path(os.environ["EPUBCHECK_JAR"])
    (root / "checker").mkdir()
    sandbox_checker.copy(jar, root / "checker/epubcheck.jar")
    shutil.copytree(jar.parent / "lib", root / "checker/lib")
    subprocess.run(
        ["icacls", str(root), "/grant", "*S-1-15-2-1:(OI)(CI)RX"],
        check=True,
        stdout=subprocess.DEVNULL,
    )
    warm(root)
    return root


if __name__ == "__main__":
    prepare(sys.argv[1])
