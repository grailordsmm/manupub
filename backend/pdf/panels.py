"""Conservative comic gutter detection and script-free tap targets."""

from lxml import etree as ET
from PIL import Image

from ..epub import NS


def bands(values, minimum):
    spans = []
    for i, ink in enumerate(values):
        if ink:
            if not spans or i - spans[-1][1] >= minimum:
                spans.append([i, i + 1])
            else:
                spans[-1][1] = i + 1
    return spans


def framed(portion):
    # A speech balloon on a white background may have very little ink.
    rows = portion.resize((1, portion.height), Image.Resampling.BOX).tobytes()
    cols = portion.resize((portion.width, 1), Image.Resampling.BOX).tobytes()
    return all(max(edge) > 190 for edge in (rows[:3], rows[-3:], cols[:3], cols[-3:]))


def detect(image, rtl=False):
    """Look for substantial rectangles separated by white rows and columns."""
    sample = image.convert("L")
    sample.thumbnail((720, 720), Image.Resampling.BOX)
    ink = sample.point(lambda v: 255 if v < 235 else 0)
    w, h = ink.size
    rows = bands(ink.resize((1, h), Image.Resampling.BOX).tobytes(), max(3, h // 100))
    regions = []
    for top, bottom in rows:
        if bottom - top < h * 0.12:
            continue
        row = ink.crop((0, top, w, bottom))
        columns = bands(
            row.resize((w, 1), Image.Resampling.BOX).tobytes(), max(3, w // 100)
        )
        for left, right in reversed(columns) if rtl else columns:
            if right - left < w * 0.15:
                continue
            rect = ink.crop((left, top, right, bottom)).getbbox()
            if not rect:
                continue
            a, b, c, d = rect
            box = left + a, top + b, left + c, top + d
            portion = ink.crop(box)
            if (
                portion.height < h * 0.12
                or portion.histogram()[255] < 0.15 * portion.width * portion.height
                and not framed(portion)
            ):
                continue
            regions.append(box)
    if (
        not 2 <= len(regions) <= 16
        or sum((c - a) * (d - b) for a, b, c, d in regions) < w * h * 0.38
    ):
        return []
    return [
        tuple(
            round(v * s) for v, s in zip(box, (image.width / w, image.height / h) * 2)
        )
        for box in regions
    ]


CSS = """
.panel, .return { position:absolute; z-index:2; display:block; }
.panel:focus-visible { outline:3px solid #2874db; }
.return { display:none; left:0; top:0; width:100%; height:100%; z-index:3; }
.return:target { display:block; }
.return:target ~ .panel { display:none; }
"""


def controls(body, key, boxes, width, height):
    """One SVG scene per page. A second tap restores the entire page."""
    rules = []
    for i, (l, t, r, b) in enumerate(boxes, 1):
        target = f"{key}-panel-{i}"
        scale = min(width / (r - l), height / (b - t)) * 0.98
        x = (width - (l + r) * scale) / 2
        y = (height - (t + b) * scale) / 2
        ET.SubElement(
            body,
            NS + "a",
            id=target,
            href="#full",
            attrib={"class": "return", "aria-label": "Return to full page"},
        )
        rules.append(
            f"#{target}:target ~ svg {{ transform:translate({x:.3f}px,{y:.3f}px) scale({scale:.5f}); }}"
        )
    for i, (l, t, r, b) in enumerate(boxes, 1):
        ET.SubElement(
            body,
            NS + "a",
            href=f"#{key}-panel-{i}",
            attrib={"class": "panel", "aria-label": f"Zoom to panel {i}"},
            style=f"left:{l}px;top:{t}px;width:{r - l}px;height:{b - t}px",
        )
    return "\n".join(rules)
