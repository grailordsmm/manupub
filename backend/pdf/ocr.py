"""Tesseract is loaded only for selected raster regions."""

import os
import re
from contextlib import contextmanager
from contextvars import ContextVar
from pathlib import Path

from ..reasons import Refusal
from .layout import Word

_active = ContextVar("ocr", default=None)


@contextmanager
def document_ocr():
    pool = {}
    token = _active.set(pool)
    try:
        yield
    finally:
        _active.reset(token)
        for api in pool.values():
            api.End()


@contextmanager
def engine(folder, lang):
    from tesserocr import PSM, PyTessBaseAPI

    pool = _active.get()
    if pool is None:
        with PyTessBaseAPI(path=str(folder), lang=lang, psm=PSM.AUTO) as api:
            yield api
        return
    key = (folder, lang)
    if key not in pool:
        pool[key] = PyTessBaseAPI(path=str(folder), lang=lang, psm=PSM.AUTO)
    api = pool[key]
    try:
        yield api
    finally:
        api.Clear()
        api.ClearAdaptiveClassifier()


def scan_angle(image):
    """Estimate baseline skew from horizontal ink projections on a small copy."""
    from PIL import Image, ImageOps

    thumb = ImageOps.invert(image.convert("L"))
    thumb.thumbnail((500, 500))

    def energy(angle):
        rotated = thumb.rotate(angle, expand=True)
        values = rotated.resize((1, rotated.height), Image.Resampling.BOX).getdata()
        return sum(v * v for v in values) / rotated.height

    base = energy(0)
    best = max((energy(angle), angle) for angle in (-4, -3, -2, -1, 1, 2, 3, 4, 90))
    return best[1] if best[0] > base * 1.2 else 0


def recognize(image, origin, scale, language):
    folder = Path(
        os.getenv(
            "BOOKHIIV_TESSDATA",
            Path(__file__).resolve().parents[2] / ".tools" / "tessdata",
        )
    )
    lang = {
        "en": "eng",
        "es": "spa",
        "fr": "fra",
        "de": "deu",
        "nl": "nld",
        "it": "ita",
        "pt": "por",
    }.get(language.split("-")[0].lower(), language.lower())
    if (
        not re.fullmatch("[a-z]{3}", lang)
        or not (folder / (lang + ".traineddata")).is_file()
    ):
        raise Refusal(
            "pdf_ocr_language",
            "Install OCR language data for this manuscript or use fixed layout.",
        )
    extras = os.getenv("BOOKHIIV_OCR_EXTRA_LANGUAGES", "").split("+")
    for extra in extras[:2]:
        if (
            re.fullmatch("[a-z]{3}", extra)
            and extra != lang
            and (folder / (extra + ".traineddata")).is_file()
        ):
            lang += "+" + extra
    x, y = origin
    words = []
    rows = {}
    with engine(folder, lang) as api:
        api.SetImage(image)
        if not api.Recognize(timeout=30000):
            raise Refusal(
                "pdf_ocr_failed", "OCR timed out. Review the page or use fixed layout."
            )
        result = api.GetTSVText(0)

        def quality(tsv):
            scores = [
                float(cols[10])
                for row in tsv.splitlines()
                if len(cols := row.split("\t", 11)) == 12 and cols[0] == "5"
            ]
            return sum(score >= 80 for score in scores), sum(scores) / max(
                1, len(scores)
            )

        def sideways(tsv):
            """Automatic layout reads a turned page but keeps its upright boxes."""
            tall = [
                int(cols[9]) > int(cols[8])
                for row in tsv.splitlines()
                if len(cols := row.split("\t", 11)) == 12
                and cols[0] == "5"
                and len(cols[11].strip()) >= 4
            ]
            return len(tall) >= 4 and sum(tall) > 0.7 * len(tall)

        def stray(tsv):
            """Stacked first letters can be mistaken for a line of sideways text."""
            boxes = [
                (int(cols[8]), int(cols[9]), float(cols[10]))
                for row in tsv.splitlines()
                if len(cols := row.split("\t", 11)) == 12 and cols[0] == "5"
            ]
            heights = sorted(h for _, h, _ in boxes)
            return bool(boxes) and any(
                h > 4 * heights[len(heights) // 2] and h > 3 * w and score < 50
                for w, h, score in boxes
            )

        turned = sideways(result)
        if not turned and stray(result):
            from tesserocr import PSM

            api.SetPageSegMode(PSM.SINGLE_COLUMN)
            try:
                if api.Recognize(timeout=10000):
                    retry = api.GetTSVText(0)
                    if not stray(retry) and quality(retry)[1] > quality(result)[1]:
                        result = retry
            finally:
                api.SetPageSegMode(PSM.AUTO)
        if (
            turned or quality(result)[1] < 65
        ) and image.width * image.height < 8_000_000:
            from PIL import Image, ImageFilter, ImageOps
            from tesserocr import PSM

            skew = 90 if turned else scan_angle(image)
            if turned:
                # Its boxes cannot be used, whatever the confidence.
                result = ""
            original = scale
            api.SetPageSegMode(PSM.SINGLE_BLOCK)
            try:
                # Ink projections cannot tell a page from its upside-down copy.
                for angle in (skew, skew + 180):
                    prepared = ImageOps.autocontrast(image.convert("L"))
                    if angle:
                        prepared = prepared.rotate(
                            angle,
                            expand=True,
                            fillcolor=255,
                            resample=Image.Resampling.BICUBIC,
                        )
                    width = prepared.width
                    if prepared.width * prepared.height < 1_500_000:
                        prepared = prepared.resize(
                            (prepared.width * 2, prepared.height * 2),
                            Image.Resampling.LANCZOS,
                        )
                    else:
                        prepared = prepared.filter(ImageFilter.MedianFilter(3))
                    api.SetImage(prepared)
                    if api.Recognize(timeout=10000):
                        retry = api.GetTSVText(0)
                        if quality(retry) > quality(result) and quality(retry)[0] >= (
                            4 if angle else 1
                        ):
                            result = retry
                            image.info["ocr_rotation"] = angle
                            # A page turned on its side must still fit its own frame.
                            fit = 1
                            if skew == 90:
                                fit = max(
                                    image.height / image.width,
                                    image.width / image.height,
                                )
                            image.info["ocr_scale"] = original * fit
                            scale = original * fit * prepared.width / width
                    if quality(result)[1] >= 65:
                        break
            finally:
                api.SetPageSegMode(PSM.AUTO)
        for row in result.splitlines():
            parts = row.split("\t", 11)
            if len(parts) != 12:
                continue
            left, top, w, h = (int(n) / scale for n in parts[6:10])
            if parts[0] == "4":
                rows[tuple(parts[2:5])] = top, h
            if parts[0] != "5" or not parts[-1].strip():
                continue
            # Letters with tails sit lower than the rest, so a word box alone
            # cannot tell which words share a line. The recognized line can.
            top, h = rows.get(tuple(parts[2:5]), (top, h))
            words.append(
                Word(
                    parts[-1],
                    x + left,
                    y + top,
                    x + left + w,
                    y + top + h,
                    h,
                    confidence=float(parts[10]),
                )
            )
    return words
