"""Build a reflowable book from text geometry and selective local OCR."""

import itertools
import os
import re
from base64 import b64encode
from collections import Counter, defaultdict
from dataclasses import dataclass, field, replace
from hashlib import sha256
from io import BytesIO
from statistics import median

from PIL import Image, ImageChops, ImageDraw, ImageFilter

from ..layouts import look
from ..model import Asset, Block, Book, Bounds, Cell, Node, Run, Section, Style
from ..notes import link_runs
from ..reasons import Refusal
from ..word_chapters import chapter_line
from ..word_elements import CONTENTS
from ..word_simplify import clean_url
from ..word_structure import element_counts
from .evidence import annotate
from .fonts import collect_fonts, family_name
from .graphics import TooComplex, find_art, find_grids, mark_words, sort_shapes
from .hyphens import HYPHENS, Joiner, opens_word
from .imprint import structure_imprint
from .layout import (
    ENDING,
    FOLIO,
    Line,
    Word,
    continuation,
    drop_caps,
    flows,
    heading,
    lines,
    margin_key,
    native,
    opening_lines,
    reading_order,
    runs,
)
from .ocr import document_ocr, recognize
from .source import open_pdf, png, render
from .structure import (
    MATTER,
    STARTS,
    analyze,
    double_spacing,
    identify,
    split_number,
    title_lines,
)

# One page that cannot flow becomes a picture. The other pages keep their text.
PAGE_ISSUES = {"pdf_complex", "pdf_ocr_language", "pdf_ocr_failed"}
# Enough to judge a scan without growing the analysis response.
CROPS = 40
PROSE = {"prose", "compact", "indented"}


def complex_page(n, reason):
    return Refusal("pdf_complex", f"{reason} on page {n}. Use fixed layout.")


def artwork(image, n, box, assets, files, *, photo=False):
    data, kind = png(image), "png"
    if photo and len(data) > 300_000:
        compact = BytesIO()
        image.convert("RGB").save(compact, "JPEG", quality=88)
        if len(compact.getvalue()) < len(data) / 2:
            data, kind = compact.getvalue(), "jpg"
    key = sha256(data).hexdigest() + "." + kind
    files[key] = data
    if sum(map(len, files.values())) > 40_000_000:
        raise Refusal("pdf_too_long", "Extracted image budget exceeded")
    asset = Asset(
        id=f"img{len(assets) + 1}",
        key=key,
        sourceRef=f"page{n}#image{len(assets) + 1}",
        mediaType="image/png" if kind == "png" else "image/jpeg",
        width=image.width,
        height=image.height,
    )
    assets.append(asset)
    return Line(n, [Word("", *box, 12)], asset=asset.id)


def lines_for_imprint(content):
    rows = []
    for line in sorted(content, key=lambda l: (l.bottom, l.left)):
        if (
            rows
            and not line.figure
            and not rows[-1].figure
            and abs(line.bottom - rows[-1].bottom) < 1
            and rows[-1].right < line.left
        ):
            rows[-1].words.extend(line.words)
        else:
            rows.append(line)
    return rows


def ruled_header(page, shapes, geometry, content):
    """Join folio and running title only above one isolated top rule."""
    if len(shapes) != 1 or page.bitmap_resources:
        return False
    rule = shapes[0]
    if len(rule.points) != 2 or rule.line_width > 1:
        return False
    a, b = rule.points
    y = geometry.heightPt - a.y
    if (
        a.y != b.y
        or abs(a.x - b.x) < 0.5 * geometry.widthPt
        or not 0 < y < 0.09 * geometry.heightPt
    ):
        return False
    header = [l for l in content if l.bottom <= y + 2]
    if (
        not header
        or len(header) == len(content)
        or any(l.top < y + 2 for l in content if l not in header)
    ):
        return False
    if max(l.top for l in header) - min(l.top for l in header) > 3:
        return False
    cells = sorted((w for l in header for w in l.words), key=lambda w: w.left)
    if not (cells[0].text.isdecimal() or cells[-1].text.isdecimal()):
        return False
    content[:] = [Line(geometry.number, cells)] + [
        l for l in content if l not in header
    ]
    return True


def illustrated_opener(content, geometry, page):
    if not 1 <= len(content) <= 4 or len(page.bitmap_resources) != 1:
        return False
    bounds = (
        page.bitmap_resources[0]
        .rect.to_bounding_box()
        .to_top_left_origin(page_height=geometry.heightPt)
    )
    return (
        bounds.width > geometry.widthPt * 0.45
        and bounds.height > geometry.heightPt * 0.25
        and all(
            l.bottom < bounds.t
            and l.size >= 16
            and abs(l.left + l.right - geometry.widthPt) < geometry.widthPt * 0.12
            for l in content
        )
    )


def print_art(page, shapes, geometry, pdf, words, assets, files, warn):
    n = geometry.number
    w, h = geometry.widthPt, geometry.heightPt
    points = [pt for shape in shapes for pt in shape.points]
    if not points or page.bitmap_resources:
        return None
    top = max(0, h - max(p.y for p in points) - 2)
    bottom = min(h, h - min(p.y for p in points) + 2)
    if (
        n <= 6
        and len(points) > 20
        and words
        and bottom < min(word.top for word in words)
    ):
        left = max(0, min(p.x for p in points) - 2)
        right = min(w, max(p.x for p in points) + 2)
        image = render(pdf, n - 1, 3).crop(
            (int(left * 3), int(top * 3), round(right * 3), round(bottom * 3))
        )
        warn(
            "title_art",
            n,
            "The lettering on the title page was kept as a picture.",
        )
        return [artwork(image, n, (left, top, right, bottom), assets, files)]
    if (
        len(points) == 2
        and points[0].y == points[1].y
        and shapes[0].line_width <= 1
        and words
        and top > max((word.bottom for word in words), default=h)
    ):
        image = render(pdf, n - 1, 2).crop(
            (0, int(top * 2), round(w * 2), round(bottom * 2))
        )
        rule = artwork(image, n, (0, top, w, bottom), assets, files)
        assets[-1].decorative = True
        return [rule]
    return None


def tables(grids, words, n):
    """Move words inside ruled cells into table lines."""
    result = []
    for grid in grids:
        rows = {}
        used = []
        for row, _, tall, wide, (left, top, right, bottom) in grid.cells:
            inside = [
                w
                for w in words
                if left <= (w.left + w.right) / 2 <= right
                and top <= (w.top + w.bottom) / 2 <= bottom
            ]
            used += inside
            rows.setdefault(row, []).append((lines(inside, n), tall, wide))
        if not used:
            continue
        taken = {id(w) for w in used}
        words = [w for w in words if id(w) not in taken]
        box = grid.left, grid.top, grid.right, grid.bottom
        result.append(Line(n, [Word("", *box, 12)], table=list(rows.values())))
    return result, words


def graphics(page, geometry, pdf, words, assets, files, warn):
    """Return figure lines, remaining words, kept shapes and separating rules."""
    n = geometry.number
    w, h = geometry.widthPt, geometry.heightPt
    shapes = mark_words(sort_shapes(page.shapes, w, h), words)
    pictures = []
    for img in page.bitmap_resources:
        b = img.rect.to_bounding_box().to_top_left_origin(page_height=h)
        pictures.append((b.l, b.t, b.r, b.b))
    grids, rest = find_grids(shapes)
    figures, words = tables(grids, words, n)
    if len(figures) != len(grids):
        rest += [s for s in shapes if s not in rest and not figures]
    found = [
        artwork(
            render(pdf, n - 1, 3).crop(tuple(round(v * 3) for v in box)),
            n,
            box,
            assets,
            files,
            photo=True,
        )
        for box in find_art(rest, words, pictures, w, h)
    ]
    if found:
        warn(
            "image_review",
            n,
            "A drawing was kept as a picture. Check that it reads well in the preview.",
        )
    return figures + found, words, [s for s in rest if s.kind == "rule"]


def residual_graphics(image, words, x, y, scale=3):
    """Find drawings left once the recognized words are erased, as page boxes.

    Compare ink with the local paper shade, so grey scans stay readable. Dust,
    printed rules and shadows along the page edge are not drawings. Unread text is
    returned as None, because its place in the reading order is unknown.
    """
    grey = image.convert("L")
    # The usual paper shade limits how dark a local background may be.
    histogram = grey.histogram()
    usual = max(range(96, 256), key=histogram.__getitem__)
    small = grey.reduce(12).filter(ImageFilter.MaxFilter(9))
    paper = small.filter(ImageFilter.GaussianBlur(4)).resize(
        grey.size, Image.Resampling.BILINEAR
    )
    paper = paper.point([max(v, usual - 60) for v in range(256)])
    ink = ImageChops.subtract(paper, grey).point([255 * (v > 45) for v in range(256)])
    draw = ImageDraw.Draw(ink)
    for word in words:
        draw.rectangle(
            (
                (word.left - x) * scale - 3,
                (word.top - y) * scale - 3,
                (word.right - x) * scale + 3,
                (word.bottom - y) * scale + 3,
            ),
            fill=0,
        )
    step = 6
    cells = ink.reduce(step)
    wide, high = cells.size
    # Two points per cell. A hairline still covers an eighth of its cells.
    dark = {i for i, v in enumerate(cells.tobytes()) if v > 28}
    unit = step / scale
    text_size = median(w.size for w in words) if words else 12
    found, letters = [], 0
    while dark:
        stack = [dark.pop()]
        left = right = stack[0] % wide
        top = bottom = stack[0] // wide
        while stack:
            i = stack.pop()
            column, row = i % wide, i // wide
            left, right = min(left, column), max(right, column)
            top, bottom = min(top, row), max(bottom, row)
            for dx in (-1, 0, 1):
                if not 0 <= column + dx < wide:
                    continue
                for dy in (-wide, 0, wide):
                    if (j := i + dx + dy) in dark:
                        dark.remove(j)
                        stack.append(j)
        across, down = right - left + 1, bottom - top + 1
        thin, long = sorted((across * unit, down * unit))
        if long <= 1.6 * text_size:
            letters += long >= 0.5 * text_size
            continue
        shadow = ((left == 0 or right == wide - 1) and across <= 0.06 * wide) or (
            (top == 0 or bottom == high - 1) and down <= 0.06 * high
        )
        if shadow or (thin <= 4 and long >= 5 * thin):
            continue
        found.append(
            [
                x + left * unit,
                y + top * unit,
                x + (right + 1) * unit,
                y + (bottom + 1) * unit,
            ]
        )
    return None if letters >= 20 else found


def word_crop(image, word, n, x, y, scale):
    """A small picture of one uncertain word with its neighbors, for review."""
    side = 4 * word.size
    part = image.crop(
        (
            max(0, round((word.left - x - side) * scale)),
            max(0, round((word.top - y - 3) * scale)),
            min(image.width, round((word.right - x + side) * scale)),
            min(image.height, round((word.bottom - y + 3) * scale)),
        )
    ).convert("L")
    part.thumbnail((420, 60))
    data = b64encode(png(part.quantize(16))).decode()
    return {
        "page": n,
        "text": word.text[:80],
        "confidence": round(word.confidence, 1),
        "image": "data:image/png;base64," + data,
    }


def separate_graphics(boxes, words):
    """Group drawings into bands with their labels. Return bands and other words."""
    bands = [list(b) for b in boxes]
    rest = list(words)
    changed = True
    while changed:
        changed = False
        for word in list(rest):
            for band in bands:
                if (
                    word.left < band[2] + 4
                    and word.right > band[0] - 4
                    and word.top < band[3]
                    and word.bottom > band[1]
                ):
                    band[:] = (
                        min(band[0], word.left),
                        min(band[1], word.top),
                        max(band[2], word.right),
                        max(band[3], word.bottom),
                    )
                    rest.remove(word)
                    changed = True
                    break
        bands.sort(key=lambda b: b[1])
        merged = []
        for band in bands:
            if merged and band[1] <= merged[-1][3] + 10:
                last = merged[-1]
                last[:] = (
                    min(last[0], band[0]),
                    last[1],
                    max(last[2], band[2]),
                    max(last[3], band[3]),
                )
                changed = True
            else:
                merged.append(band)
        bands = merged
    return bands, rest


def regions(
    page,
    geometry,
    pdf,
    words,
    language,
    assets,
    files,
    stats,
    warn,
    *,
    illustration=False,
    crops=None,
):
    n = geometry.number
    raster = None
    objects = []
    seen = set()
    for img in page.bitmap_resources:
        bounds = img.rect.to_bounding_box().to_top_left_origin(
            page_height=geometry.heightPt
        )
        x, y, right, bottom = box = (
            max(0, bounds.l),
            max(0, bounds.t),
            min(geometry.widthPt, bounds.r),
            min(geometry.heightPt, bounds.b),
        )
        if box in seen or right <= x or bottom <= y:
            continue
        seen.add(box)
        if len(seen) > 60:
            raise complex_page(n, "Too many image regions")
        fraction = (right - x) * (bottom - y) / (geometry.widthPt * geometry.heightPt)
        overlap = [
            w
            for w in words
            if x <= (w.left + w.right) / 2 <= right
            and y <= (w.top + w.bottom) / 2 <= bottom
        ]
        if raster is None:
            raster = render(pdf, n - 1, 3)
        crop = raster.crop(tuple(round(v * 3) for v in box))
        if overlap:
            # Mask existing text before looking for additional scanned lines.
            # A dense background cannot safely be treated as a paper scan.
            if fraction < 0.70:
                raise complex_page(n, "Overlaid artwork")
            draw = ImageDraw.Draw(crop)
            for w in overlap:
                draw.rectangle(
                    (
                        (w.left - x - 2) * 3,
                        (w.top - y - 3) * 3,
                        (w.right - x + 2) * 3,
                        (w.bottom - y + 3) * 3,
                    ),
                    fill="white",
                )
            histogram = crop.convert("L").histogram()
            ink = sum(histogram[:160]) / sum(histogram)
            if ink > 0.16:
                raise complex_page(n, "Complex image and text overlay")
            warn(
                "text_layer",
                n,
                "This PDF is a scan that already contains text, so that text was used.",
            )
            if ink < 0.0001:
                continue
        if min(crop.size) < 1:
            raise complex_page(n, "Subpixel graphic")
        if not illustration and (fraction >= 0.12 or not words):
            try:
                found = recognize(crop, (x, y), 3, language)
            except (ImportError, RuntimeError) as exc:
                raise Refusal(
                    "pdf_ocr_failed",
                    f"OCR failed on page {n}. Check Tesseract and its language data or use fixed layout.",
                ) from exc
            stats["ocrRegions"] += 1
            if n not in stats["ocrPages"]:
                stats["ocrPages"].append(n)
            sure = sum(w.confidence >= 80 for w in found)
            stats["scanned"][n] = stats["scanned"].get(n, 0) + sure
            if crop.info.get("ocr_rotation") and (overlap or fraction < 0.90 or words):
                raise complex_page(n, "Rotated text within artwork")
            drawn = []
            if found:
                scale = crop.info.get("ocr_scale", 3)
                upright = crop
                if angle := crop.info.get("ocr_rotation"):
                    upright = crop.rotate(angle, expand=True, fillcolor="white")
                drawn = residual_graphics(upright, found, x, y, scale)
            if drawn or drawn is None:
                if overlap:
                    raise complex_page(n, "Graphics behind a text layer")
                bands, rest = separate_graphics(drawn or [], found)
                warn(
                    "image_review",
                    n,
                    "We kept a graphic with text as a picture. Check it in the preview.",
                )
                # Most of the text must stand clear of the drawings to flow.
                if drawn is None or len(rest) < max(8, len(found) / 2):
                    objects.append(artwork(crop, n, box, assets, files))
                    continue
                for band in bands:
                    area = (
                        max(x, band[0] - 2),
                        max(y, band[1] - 2),
                        min(x + upright.width / scale, band[2] + 2),
                        min(y + upright.height / scale, band[3] + 2),
                    )
                    part = upright.crop(
                        tuple(
                            round((v - o) * scale)
                            for v, o in zip(area, (x, y, x, y), strict=True)
                        )
                    )
                    objects.append(artwork(part, n, area, assets, files))
                found = rest
            if found:
                if crop.info.get("ocr_rotation"):
                    warn(
                        "ocr_rotation",
                        n,
                        "We straightened scanned text. Review positions are on the corrected page.",
                    )
                stats["ocrWords"] += len(found)
                # Tesseract often reads a capital I that stands alone as a bar.
                uncertain = [w for w in found if w.confidence < 80 or w.text == "|"]
                for w in uncertain:
                    stats["uncertainWords"].append(
                        {
                            "page": n,
                            "xPt": round(w.left, 2),
                            "yPt": round(w.top, 2),
                            "confidence": round(w.confidence, 1),
                        }
                    )
                    if crops is not None and len(crops) < CROPS:
                        crops.append(word_crop(upright, w, n, x, y, scale))
                warn(
                    "ocr_review",
                    n,
                    "We read text from scanned pages. Check names, numbers and accents against your PDF.",
                )
                objects.extend(lines(found, n))
                continue
        if overlap:
            raise complex_page(n, "Review unmatched scan content")
        objects.append(artwork(crop, n, box, assets, files, photo=True))
        warn(
            "image_review",
            n,
            "Pictures were kept in place, without descriptions for readers who can’t see them.",
        )
    return objects


def extract_pdf(path, *, remove_running=False, extract_fonts=True, **kwargs):
    with open_pdf(path, **kwargs) as (pdf, _, source, meta):
        book, stats = assemble(read_pages(pdf, source, meta), remove_running)
        if extract_fonts:
            collect_fonts(book, pdf.reader)
        return book, stats


def restore_quotes(words, original):
    """Restore only quote glyphs with unambiguous native PDF context."""
    fold = str.maketrans("\u2018\u2019\u201c\u201d", "''\"\"")

    def contexts(text):
        plain = text.translate(fold)
        for i, c in enumerate(plain):
            if c in "'\"":
                yield (
                    i,
                    plain[max(0, i - 5) : i].casefold(),
                    plain[i : i + 6].casefold(),
                )

    source = "".join(original.split())
    variants = defaultdict(set)
    for i, left, right in contexts(source):
        variants[left, right].add(source[i])
    chars = [
        (word, j) for word in words for j, c in enumerate(word.text) if not c.isspace()
    ]
    text = "".join(word.text[j] for word, j in chars)
    for i, left, right in contexts(text):
        matches = variants.get((left, right))
        if matches and len(matches) == 1 and text[i] in "'\"":
            word, j = chars[i]
            word.text = word.text[:j] + next(iter(matches)) + word.text[j + 1 :]


@dataclass
class Reading:
    """Page content shared by every version of the book."""

    source: object
    meta: object
    pages: list = field(default_factory=list)
    rules: dict = field(default_factory=dict)
    assets: list = field(default_factory=list)
    files: dict = field(default_factory=dict)
    warnings: list = field(default_factory=list)
    stats: dict = field(default_factory=dict)
    front: dict = field(default_factory=dict)
    illustrated: set = field(default_factory=set)
    ruled: set = field(default_factory=set)
    listings: set = field(default_factory=set)
    crops: list = field(default_factory=list)
    reviews: dict = field(default_factory=dict)
    raw: bytes = b""
    joiner: object = None

    def warn(self, code, n, message):
        self.warnings.append(
            {"code": code, "sourceRef": f"page{n}", "message": message}
        )

    def mark(self):
        return (
            len(self.assets),
            set(self.files),
            len(self.warnings),
            {
                k: len(v) if isinstance(v, list) else v
                for k, v in self.stats.items()
                if k != "scanned"
            },
        )

    def rewind(self, mark, n):
        """Forget what a failed page added before it is kept as a picture."""
        assets, files, warnings, stats = mark
        del self.assets[assets:]
        self.files = {k: v for k, v in self.files.items() if k in files}
        del self.warnings[warnings:]
        for key, value in stats.items():
            if isinstance(self.stats[key], list):
                del self.stats[key][value:]
            else:
                self.stats[key] = value
        self.front.pop(n, None)
        self.illustrated.discard(n)
        self.ruled.discard(n)
        self.listings.discard(n)
        self.crops = [c for c in self.crops if c["page"] != n]


def arrange(content, width, rules=()):
    """Order a page. Margin text goes first or last if it breaks the main text."""
    try:
        return reading_order(content, width, rules)
    except Refusal:
        margin = [l for l in content if l.isolated or l.running]
        if not margin:
            raise
        body = [l for l in content if not (l.isolated or l.running)]
        middle = min((l.top for l in body), default=0)
        margin.sort(key=lambda l: (l.top, l.left))
        return (
            [l for l in margin if l.top < middle]
            + reading_order(body, width, rules)
            + [l for l in margin if l.top >= middle]
        )


def inventory_lines(content):
    """Visit table cells in reading order alongside text and picture lines."""
    for line in content:
        if line.table:
            for row in line.table:
                for cell, _, _ in row:
                    yield from cell
        else:
            yield line


def text_rows(rows, i):
    """Count rows of short words set in columns with far more gap than text."""
    first = rows[i]
    if not 2 <= len(first) <= 6:
        return 0
    if not any(len(row) == 1 and len(row[0].words) > 5 for row in rows):
        # A page made only of columns is prose, verse or an index.
        return 0
    lefts = [l.left for l in first]
    count = 0
    for before, row in zip([None, *rows[i:]], rows[i:]):
        if (
            len(row) != len(first)
            or any(l.figure or l.ocr or len(l.words) > 5 for l in row)
            or any(abs(l.left - x) >= 4 for l, x in zip(row, lefts, strict=True))
            # Sentences, continued lines and index entries belong to columns.
            or any(re.search(r"[.!?,;:—-]$|^[a-z]", l.text) for l in row)
            or re.search(r"\d$", row[0].text)
            # Columns of prose fill their measure. Table cells do not.
            or any(
                l.right - l.left > 0.6 * (x - l.left)
                for l, x in zip(row, lefts[1:], strict=False)
            )
            or before
            and row[0].top - before[0].top >= 3 * first[0].size
        ):
            break
        count += 1
    return count


def table_line(rows):
    """One line that holds a whole table. Each cell lists its printed lines."""
    words = [c for row in rows for cell in row for c in cell]
    box = (
        min(c.left for c in words),
        min(c.top for c in words),
        max(c.right for c in words),
        max(c.bottom for c in words),
    )
    return Line(
        words[0].page,
        [Word("", *box, 12)],
        table=[[(cell, 1, 1) for cell in row] for row in rows],
    )


def wrapped_rows(rows, i):
    """Read a table whose cells run over several printed lines.

    Printed rows must stand clearly further apart than the lines within a cell.
    Return its cells and the number of lines used, or None.
    """
    first = rows[i]
    if text_rows(rows, i) < 1:
        return None
    lefts = [l.left for l in first]
    cells, used = [[[l] for l in first]], 1
    apart, within = [], []
    for before, row in itertools.pairwise(rows[i:]):
        step = row[0].top - before[0].top
        places = [
            next((k for k, x in enumerate(lefts) if abs(l.left - x) < 4), None)
            for l in row
        ]
        if (
            None in places
            or len(set(places)) != len(places)
            or step >= 4 * first[0].size
            or any(l.figure or l.ocr or len(l.words) > 6 for l in row)
            or any(
                k + 1 < len(lefts) and l.right > lefts[k + 1] - 0.5 * l.size
                for k, l in zip(places, row, strict=True)
            )
        ):
            break
        if len(row) == len(first):
            if any(re.search(r"[.!?]$", l.text) for l in row):
                break
            cells.append([[l] for l in row])
            apart.append(step)
        else:
            if step >= 1.7 * first[0].size:
                break
            for k, l in zip(places, row, strict=True):
                cells[-1][k].append(l)
            within.append(step)
        used += 1
    if len(cells) < 3 or not within or min(apart) < 1.25 * max(within):
        return None
    return cells, used


def join_tables(reading):
    """Continue a table at the top of the next page when its columns agree."""

    def edge(content, last):
        body = [l for l in content if not l.running]
        return body[-1 if last else 0] if body else None

    def lefts(rows):
        return [
            min((l.left for l in cell), default=None)
            for row in rows[:1]
            for cell, _, _ in row
        ]

    start = None
    for content, geometry in zip(reading.pages, reading.source.pages, strict=True):
        table = edge(content, False)
        if (
            start
            and table is not None
            and table.table
            and all(tall == wide == 1 for row in table.table for _, tall, wide in row)
            and len(old := lefts(start.table)) == len(new := lefts(table.table))
            and None not in old + new
            and abs(old[0] - new[0]) < 4
            and all(abs(a - b) < 30 for a, b in zip(old, new, strict=True))
        ):
            start.table = [*start.table, *table.table]
            content.remove(table)
            reading.stats["joinedTables"] += 1
            if any(not l.running for l in content):
                start = None
        else:
            start = None
        table = edge(content, True)
        if table is not None and table.table:
            start = table if table.bottom > geometry.heightPt * 0.6 else None


def numeric_tables(content):
    """Only turn repeated, aligned rows with numeric data into borderless tables."""
    rows = []
    for line in sorted(content, key=lambda l: (l.top, l.left)):
        if not rows or abs(rows[-1][0].top - line.top) > 2:
            rows.append([])
        rows[-1].append(line)
    result = []
    i = 0
    while i < len(rows):
        first = rows[i]
        j = i + 1
        if 2 <= len(first) <= 10 and all(not c.figure and not c.ocr for c in first):
            while (
                j < len(rows)
                and len(rows[j]) == len(first)
                and rows[j][0].top - rows[j - 1][0].top < 3 * first[0].size
                and all(
                    not b.figure
                    and not b.ocr
                    and (abs(a.left - b.left) < 4 or k and abs(a.right - b.right) < 4)
                    and (k == 0 or re.fullmatch(r"[$€£+-]?[0-9][0-9.,]*%?", b.text))
                    for k, (a, b) in enumerate(zip(first, rows[j], strict=True))
                )
            ):
                j += 1
        if j - i < 4 and (wrapped := wrapped_rows(rows, i)):
            cells, used = wrapped
            result.append(table_line(cells))
            i += used
            continue
        if j - i < 4 and (k := text_rows(rows, i)) >= 3:
            j = i + k
        if j - i >= 4 or j - i == 3 and text_rows(rows, i) >= 3:
            region = rows[i:j]
            above = result[-len(first) :]
            if (
                len(above) == len(first)
                and not any(l.figure or l.ocr for l in above)
                and max(l.top for l in above) - min(l.top for l in above) <= 2
                and 0 < first[0].top - above[0].top < 3 * first[0].size
                and all(
                    abs(a.left - b.left) < 4
                    or abs(a.right - b.right) < 4
                    or abs(a.left + a.right - b.left - b.right) < 8
                    for a, b in zip(above, first, strict=True)
                )
            ):
                # Column names sit over the numbers, whatever their alignment.
                region = [above, *region]
                del result[-len(first) :]
            cells = [c for row in region for c in row]
            box = (
                min(c.left for c in cells),
                min(c.top for c in cells),
                max(c.right for c in cells),
                max(c.bottom for c in cells),
            )
            result.append(
                Line(
                    first[0].page,
                    [Word("", *box, 12)],
                    table=[[([c], 1, 1) for c in row] for row in region],
                )
            )
            i = j
        else:
            result.extend(first)
            i += 1
    return result


def isolate(content, geometry, pdf, assets, files):
    """Keep only the part of a page whose order is unclear as a picture.

    Return the remaining lines with that picture in place, and the pictured lines.
    Return None when most of the page is unclear.
    """
    n = geometry.number
    text = sorted((l for l in content if not l.figure), key=lambda l: (l.top, l.left))
    clash = set()
    for i, a in enumerate(text):
        for b in text[i + 1 :]:
            if b.top >= a.bottom:
                break
            if min(a.bottom, b.bottom) - max(a.top, b.top) > 0.4 * min(a.size, b.size):
                clash.update((id(a), id(b)))
    bands = []
    for line in text:
        if id(line) not in clash:
            continue
        if bands and line.top - bands[-1][1] < 3 * line.size:
            bands[-1][1] = max(bands[-1][1], line.bottom)
        else:
            bands.append([line.top, line.bottom])
    if not bands:
        return None
    pictured = [
        l
        for l in text
        if any(l.top < bottom and l.bottom > top for top, bottom in bands)
    ]
    taken = set(map(id, pictured))
    kept = [l for l in content if id(l) not in taken]
    spared = sum(len(l.words) for l in kept if not l.figure)
    if (
        any(l.ocr for l in pictured)
        or spared < max(20, 0.35 * sum(len(l.words) for l in text))
        or any(
            l.figure and l.top < bottom and l.bottom > top
            for l in kept
            for top, bottom in bands
        )
    ):
        return None
    page = render(pdf, n - 1, 3)
    for top, bottom in bands:
        inside = [l for l in pictured if l.top < bottom and l.bottom > top]
        box = (
            max(0, min(l.left for l in inside) - 4),
            max(0, min(l.top for l in inside) - 2),
            min(geometry.widthPt, max(l.right for l in inside) + 4),
            min(geometry.heightPt, max(l.bottom for l in inside) + 2),
        )
        kept.append(
            artwork(page.crop(tuple(round(v * 3) for v in box)), n, box, assets, files)
        )
        words = " ".join(l.text for l in inside)
        assets[-1].alt = f"Part of page {n}, shown as a picture: {words}"[:900]
    return kept, pictured


def page_kind(content):
    """Name what a page holds, from the lines that will be used."""
    if not content:
        return "blank"
    text = [l for l in content if not l.asset]
    if not text:
        return "picture"
    if all(l.ocr for l in text if not l.table):
        if any(l.asset for l in content):
            return "scan-illustrated"
        return "scan" if any(not l.table for l in text) else "table"
    if any(l.ocr for l in text if not l.table):
        return "mixed"
    if any(l.column for l in text):
        return "columns"
    if any(l.table for l in text):
        return "table"
    return "illustrated" if any(l.asset for l in content) else "text"


def read_page(pdf, reading, geometry):
    n = geometry.number
    stats, assets, files = reading.stats, reading.assets, reading.files
    meta, warn = reading.meta, reading.warn
    page = pdf.page(n - 1).get_page()
    crop = page.dimension.crop_bbox
    if (
        page.dimension.angle
        or crop.l
        or crop.b
        or abs(crop.width - geometry.widthPt) > 1
        or abs(crop.height - geometry.heightPt) > 1
    ):
        raise complex_page(n, "Rotation or unusual cropping")
    if page.widgets:
        raise complex_page(n, "Form fields")
    resources = pdf.reader.pages[n - 1].get("/Resources", {})
    if resources:
        resources = resources.get_object()
    fonts = resources.get("/Font")
    fonts = fonts.get_object() if fonts else {}
    words = native(page, fonts, geometry.heightPt, n)
    stats["nativeWords"] += len(words)
    if stats["nativeWords"] > 500000:
        raise Refusal("pdf_too_long", "PDF exceeds word budget")
    # Some PDFs paint the same text twice in the same place. Collapse only
    # identical native cells on this page, never repeated prose elsewhere.
    unique = {
        (w.text, w.font, w.size, w.left, w.top, w.right, w.bottom): w for w in words
    }
    stats["overprintedWords"] += len(words) - len(unique)
    words = list(unique.values())
    if not words and not page.shapes and not page.bitmap_resources:
        if render(pdf, n - 1, 2).convert("RGB").getextrema() != ((255, 255),) * 3:
            raise complex_page(n, "No recoverable content")
        warn("blank_page", n, "An empty page was left out.")
        stats["blankPages"].append(n)
        return []
    if any("'" in w.text or '"' in w.text for w in words):
        restore_quotes(words, pdf.reader.pages[n - 1].extract_text())
    for link in page.hyperlinks:
        address = clean_url(str(link.uri)) if link.uri else None
        if not address:
            stats["droppedLinks"] += 1
            continue
        box = link.rect.to_bounding_box().to_top_left_origin(
            page_height=geometry.heightPt
        )
        for w in words:
            if (
                box.l - 1 <= (w.left + w.right) / 2 <= box.r + 1
                and box.t - 1 <= (w.top + w.bottom) / 2 <= box.b + 1
            ):
                w.href = address
    drop_caps(words, lambda a, b: opens_word(meta.language, a, b))
    content = lines(words, n)
    if illustrated_opener(content, geometry, page):
        reading.illustrated.add(n)
        warn(
            "chapter_art",
            n,
            "The picture below a chapter heading was kept. Check it in the preview.",
        )
    if page.shapes:
        shapes = [
            s.raw
            for s in mark_words(
                sort_shapes(page.shapes, geometry.widthPt, geometry.heightPt), words
            )
        ]
        if ruled_header(page, shapes, geometry, content):
            reading.ruled.add(n)
            stats["omittedRules"] += 1
        elif shapes:
            art = print_art(page, shapes, geometry, pdf, words, assets, files, warn)
            if art:
                if not assets[-1].decorative:
                    reading.front[n] = "Title page"
                content.extend(art)
            else:
                try:
                    figures, words, rules = graphics(
                        page, geometry, pdf, words, assets, files, warn
                    )
                except TooComplex as exc:
                    raise complex_page(n, str(exc)) from exc
                content = lines(words, n) + figures
                reading.rules[n] = rules
                stats["omittedRules"] += bool(rules or not figures)
    if n == 1 and not words and len(page.bitmap_resources) == 1 and len(pdf) > 1:
        box = page.bitmap_resources[0].rect.to_bounding_box()
        if box.width * box.height >= 0.95 * geometry.widthPt * geometry.heightPt:
            cover = render(pdf, 0, 2)
            if (
                sum(cover.convert("L").histogram()[:200])
                > cover.width * cover.height * 0.4
            ):
                content = [
                    artwork(
                        cover,
                        n,
                        (0, 0, geometry.widthPt, geometry.heightPt),
                        assets,
                        files,
                    )
                ]
                meta.coverAssetId = content[0].asset
                assets[-1].alt = meta.title
                reading.front[n] = "Cover"
                warn(
                    "cover_review",
                    n,
                    "The first page is a full-page picture, so it became the cover.",
                )
    if n not in reading.front:
        content += regions(
            page,
            geometry,
            pdf,
            words,
            meta.language,
            assets,
            files,
            stats,
            warn,
            illustration=n in reading.illustrated,
            crops=reading.crops,
        )
    if not content:
        raise complex_page(n, "No recoverable content")
    if n <= 8 and any(
        line.text.casefold().startswith("copyright ") for line in content
    ):
        reading.front[n] = "Copyright"
        content = lines_for_imprint(content)
        warn(
            "imprint_review",
            n,
            "Check the copyright page. Its lines were grouped row by row.",
        )
    if sum(len(line.words) for line in content) > 10000:
        raise complex_page(n, "Too many words")
    for i, line in enumerate(sorted(content, key=lambda l: (l.top, l.left))):
        line.index = i + 1
        if margin_key(line, geometry.heightPt):
            top = line.bottom < geometry.heightPt / 2
            gaps = [
                other.top - line.bottom if top else line.top - other.bottom
                for other in content
                if (other.top > line.bottom - 1 if top else other.bottom < line.top + 1)
            ]
            line.isolated = not gaps or min(gaps) > 0.6 * line.size
    # A printed contents list also has aligned numbers, but is not a table.
    listing = any(l.text.strip().casefold() in CONTENTS for l in content) or (
        n - 1 in reading.listings
        and sum(bool(re.search(r"\d$", l.text)) for l in content) >= 0.4 * len(content)
    )
    if listing:
        reading.listings.add(n)
    if not listing and not reading.rules.get(n) and not any(l.figure for l in content):
        content = numeric_tables(content)
        if any(l.table for l in content):
            warn(
                "pdf_table",
                n,
                "We reconstructed an aligned numeric table. Check the cells in the preview.",
            )
    # Check the order now, while a failing page can still be rendered in turn.
    pictured = []
    try:
        ordered = arrange(content, geometry.widthPt, reading.rules.get(n, ()))
    except Refusal:
        parted = isolate(content, geometry, pdf, assets, files)
        if not parted:
            raise
        ordered = arrange(parted[0], geometry.widthPt, reading.rules.get(n, ()))
        pictured = parted[1]
        stats["regionPages"].append(n)
        warn(
            "region_picture",
            n,
            "Part of a page, such as a table, had no clear reading order, so it was kept as a picture. The text around it can be resized.",
        )
    # Each extracted cell must survive grouping exactly once, including those
    # inside a ruled table. Keep a page picture if the extraction lost a cell.
    retained = Counter(
        id(word)
        for line in itertools.chain(inventory_lines(ordered), pictured)
        if not line.asset and not line.ocr
        for word in line.words
    )
    if retained != Counter(map(id, unique.values())):
        raise complex_page(n, "Uncertain text placement")
    return ordered


def survey(pdf, source, looks):
    """Look at the pages that a stopped reading did not reach."""
    for geometry in source.pages[len(looks) :]:
        looks.append(look(pdf.page(geometry.number - 1).get_page(), geometry))


@document_ocr()
def read_pages(pdf, source, meta, looks=None):
    """Read every page. Looks collects layout evidence, even from a refusal."""
    looks = [] if looks is None else looks
    reading = Reading(source, meta, raw=pdf.raw)
    stats = reading.stats
    stats.update(
        pdfEngine="docling-parse",
        ocrPages=[],
        ocrRegions=0,
        ocrWords=0,
        uncertainWords=[],
        pages=len(pdf),
        nativeWords=0,
        overprintedWords=0,
        blankPages=[],
        imagePages=[],
        regionPages=[],
        joinedTables=0,
        pageKinds=[],
        droppedLinks=0,
        omittedRules=0,
        scanned={},
    )
    failure = None
    for geometry in source.pages:
        n = geometry.number
        mark = reading.mark()
        looks.append(look(pdf.page(n - 1).get_page(), geometry))
        try:
            content = read_page(pdf, reading, geometry)
            looks[-1].refused = False
            looks[-1].scanned = stats["scanned"].get(n)
        except Refusal as exc:
            if exc.code not in PAGE_ISSUES:
                raise
            looks[-1].refused = exc.code == "pdf_complex" or None
            looks[-1].scanned = stats["scanned"].get(n)
            failure = failure or exc
            reading.rewind(mark, n)
            line = artwork(
                render(
                    pdf, n - 1, min(2, 2400 / max(geometry.widthPt, geometry.heightPt))
                ),
                n,
                (0, 0, geometry.widthPt, geometry.heightPt),
                reading.assets,
                reading.files,
                photo=True,
            )
            reading.assets[-1].alt = f"Page {n} of the original, shown as a picture"
            stats["imagePages"].append(n)
            content = [line]
        stats["pageKinds"].append(page_kind(content))
        reading.pages.append(content)
    if failure and not (stats["nativeWords"] or stats["ocrWords"]):
        raise failure
    if not (stats["nativeWords"] or stats["ocrWords"]):
        raise Refusal("pdf_no_text", "No usable text recognized. Use fixed layout.")
    if stats["imagePages"]:
        names = ", ".join(map(str, stats["imagePages"][:12]))
        more = len(stats["imagePages"]) - 12
        reading.warn(
            "image_pages",
            stats["imagePages"][0],
            f"The original layout is preserved as a picture on these PDF pages: {names}"
            + (f" and {more} more." if more > 0 else "."),
        )
    if stats["droppedLinks"]:
        reading.warn(
            "links_removed",
            1,
            "Links that only work inside the PDF were removed. Their text is still in the book.",
        )
    if stats["omittedRules"]:
        reading.warn(
            "rules_omitted",
            1,
            "Lines, frames and shaded backgrounds were left out. The text inside them was kept.",
        )
    annotate(pdf, reading)
    find_running(reading)
    join_tables(reading)
    identify(reading)
    reading.joiner = Joiner(
        meta.language,
        (
            w.text
            for content in reading.pages
            for line in content
            for w in (
                line.words[:-1]
                if line.words[-1].text[-1:] in "-\u2010\u00ad"
                else line.words
            )
        ),
    )
    return reading


def find_running(reading):
    """Mark headers, footers and page numbers that repeat from page to page."""
    margins = defaultdict(set)
    lonely = defaultdict(set)
    rows = []
    for content, geometry in zip(reading.pages, reading.source.pages, strict=True):
        for i, line in enumerate(content):
            if line.evidence or (
                # "Chapter" repeats on every opening page, above its number.
                i + 1 < len(content) and split_number(line, content[i + 1])
            ):
                continue
            key = margin_key(line, geometry.heightPt)
            if not key:
                continue
            rows.append((line, key))
            margins[key].add(line.page)
            if line.isolated:
                lonely[key].add(line.page)
    count = len(reading.pages)
    recurring = {
        key
        for key, pages in margins.items()
        if len(pages) >= max(2, count * 0.6)
        or ("#folio" in key[1] and len(pages) >= 3)
        or len(lonely[key]) >= 3
    }

    def band(line, key):
        return key[0], round(line.top / 2), round(line.size)

    variants = defaultdict(set)

    def pattern(line, key):
        return band(line, key), re.sub(r"\b\d+\b", "#", key[1])

    for line, key in rows:
        variants[pattern(line, key)].add(line.page)
    for line, key in rows:
        # A header that names the chapter changes, but keeps its place on the page.
        line.running = key in recurring or (
            line.isolated
            and len(variants[pattern(line, key)]) >= 3
            and not chapter_line(line.text.strip())
            and line.text.casefold() not in MATTER
        )
    if len(reading.ruled) >= 3:
        for content in reading.pages:
            if (
                content
                and content[0].page in reading.ruled
                and not content[0].evidence
                and not chapter_line(content[0].text.strip())
                and content[0].text.casefold() not in MATTER
            ):
                content[0].running = True
    found = [line for content in reading.pages for line in content if line.running]
    if found and not any(
        not line.running and not line.figure
        for content in reading.pages
        for line in content
    ):
        # A short book can consist entirely of repeated lines in the margin.
        for line in found:
            line.running = False
        found = []
    names = Counter(
        line.text
        for line in found
        if not re.fullmatch(rf"\W*{FOLIO}\W*", line.text, re.IGNORECASE)
    )
    reading.stats["running"] = {
        "pages": len({line.page for line in found}),
        "example": names.most_common(1)[0][0] if names else None,
        "numbers": len(names) < len({line.text for line in found}),
    }


def join_words(group, joiner, stats):
    """Drop print hyphens inside a paragraph. Return copies and the drop count."""
    group = [replace(line, words=list(line.words)) for line in group]
    dropped = 0
    for a, b in itertools.pairwise(group):
        dropped += close_up(a, b, joiner, stats)
    return group, dropped


def close_up(a, b, joiner, stats):
    choice = joiner.decide(a.words[-1].text, b.words[0].text)
    if not choice:
        return 0
    b.words[0] = replace(b.words[0], glued=True)
    if choice == "uncertain":
        stats["uncertainHyphens"].append(a.page)
    if choice in ("keep", "uncertain"):
        return 0
    a.words[-1] = replace(a.words[-1], text=a.words[-1].text[:-1])
    return 1


def assemble(reading, remove_running=False):
    """Retry a failed comparison once from the original, unmodified page cells."""
    try:
        return _assemble(reading, remove_running, recovery=False)
    except Refusal as exc:
        if exc.code != "content_check":
            raise
    return _assemble(reading, remove_running, recovery=True)


def _assemble(reading, remove_running, *, recovery):
    source = reading.source
    meta = reading.meta.model_copy(deep=True)
    assets = [a.model_copy() for a in reading.assets]
    files = dict(reading.files)
    warnings = [dict(w) for w in reading.warnings]
    stats = {k: list(v) if isinstance(v, list) else v for k, v in reading.stats.items()}
    stats.update(
        columns=[],
        runningMatter=[],
        hyphens=0,
        joinedPages=0,
        uncertainBreaks=[],
        uncertainHyphens=[],
    )
    front_pages, illustrated = reading.front, reading.illustrated
    joiner = reading.joiner

    def warn(code, n, message):
        warnings.append({"code": code, "sourceRef": f"page{n}", "message": message})

    if recovery:
        stats.update(recovery="source_blocks", chapterReview={}, pdfFindings=[])
        warn(
            "pdf_rebuilt",
            1,
            "We rebuilt and verified the text, formatting, links and pictures from the PDF. Some printed line breaks were kept.",
        )

    all_pages = [[replace(l) for l in content] for content in reading.pages]
    pages_found = stats["running"]["pages"]
    if pages_found:
        where = f"{pages_found} page" + ("s" if pages_found > 1 else "")
        warn(
            "running_matter",
            1,
            f"Page headers, footers or page numbers were removed from {where}."
            if remove_running
            else f"Page headers, footers or page numbers from {where} are still in the text.",
        )
    # Require a repeated, near-identical full measure across the document.
    widths = Counter(
        round(line.right - line.left)
        for content, geometry in zip(all_pages, source.pages, strict=True)
        for line in content
        if not line.ocr
        and not line.figure
        and line.right - line.left > geometry.widthPt * 0.6
    )
    measure = None
    if widths:
        width, count = widths.most_common(1)[0]
        if count >= max(24, widths.total() * 0.3):
            measure = width
            stats["justifiedWidthPt"] = width
    sections, toc, styles = [], [], {}
    # Retain print proportions in relative units, without a CSS class per block.
    sizes = [
        w.size
        for page in all_pages
        for line in page
        if not line.figure and not line.ocr
        for w in line.words
    ]
    body_size = median(sizes) if sizes else 12
    steps = [
        (b.top - a.top) / body_size
        for page in all_pages
        for a, b in itertools.pairwise(page)
        if not a.figure
        and not b.figure
        and len(a.words) >= 5
        and abs(a.size - body_size) < 0.5
        and abs(b.size - body_size) < 0.5
        and body_size < b.top - a.top < body_size * 1.8
    ]
    # Font boxes include extra space above and below the em square.
    leading = (
        min(1.7, max(1.25, round(median(steps) * 1.17, 1)))
        if len(steps) >= 12
        else None
    )
    decorative = {a.id for a in assets if a.decorative}
    anchors = set()
    label_styles = {}
    style_keys = {}
    inventory = []
    candidates = set()
    previous = None
    for content, geometry in zip(all_pages, source.pages, strict=True):
        if not content:
            continue
        body = []
        for line in content:
            if line.running:
                stats["runningMatter"].append(
                    {
                        "page": line.page,
                        "edge": "top"
                        if line.bottom < geometry.heightPt / 2
                        else "bottom",
                        "yPt": round(line.top, 1),
                        "removed": remove_running,
                    }
                )
                if remove_running:
                    continue
            body.append(line)
        if not body:
            continue
        inventory.extend(inventory_lines(body))
        ordered = (
            body
            if recovery
            else arrange(body, geometry.widthPt, reading.rules.get(geometry.number, ()))
        )
        if any(line.column for line in ordered):
            stats["columns"].append(geometry.number)
            warn(
                "columns",
                geometry.number,
                "Some pages have two columns. Check that their text reads in the right order.",
            )
            if folder := os.getenv("MANUPUB_DOCLING_ARTIFACTS"):
                from .review import check_order

                number = geometry.number
                if number not in reading.reviews:
                    try:
                        reading.reviews[number] = check_order(
                            reading.raw, number, ordered, folder
                        )
                    except (ImportError, OSError, RuntimeError, ValueError):
                        reading.reviews[number] = "unavailable"
                status = reading.reviews[number]
                stats.setdefault("layoutReview", []).append(
                    {"page": geometry.number, "status": status}
                )
                if status != "match":
                    warn(
                        "layout_review",
                        geometry.number,
                        f"Check the reading order of the columns on PDF page {geometry.number}.",
                    )
        size = median(
            [
                w.size
                for line in ordered
                for w in line.words
                if not line.figure and not line.ocr
            ]
            or [12]
        )
        start = next((i for i, l in enumerate(ordered) if not l.running), len(ordered))
        opener = (
            opening_lines(ordered[start:], geometry.widthPt, geometry.heightPt)
            if geometry.number not in front_pages
            else []
        )
        if any(l.hint not in (None, "candidate", *STARTS) for l in opener) or any(
            l.evidence or l.hint in STARTS for l in opener[1:]
        ):
            opener = []
        if geometry.number in illustrated:
            opener = ordered[:-1]
        divider = False
        if (
            len(ordered) <= 3
            and not opener
            and geometry.number not in front_pages
            and all(
                not l.figure
                and l.hint in (None, "candidate")
                and l.text.isupper()
                and abs(l.left + l.right - geometry.widthPt) < geometry.widthPt * 0.1
                for l in ordered
            )
            and ordered[0].top > geometry.heightPt * 0.2
            and ordered[0].size >= 18
        ):
            opener = ordered
            divider = (
                bool(sections)
                and geometry.number + 2 in illustrated
                and not all_pages[geometry.number]
            )
        ragged = max(
            (
                l.right - l.left
                for l in ordered
                if not (l.figure or l.column or l.ocr or l.running)
            ),
            default=0,
        )
        if ragged < geometry.widthPt * 0.55:
            ragged = None
        double = double_spacing(ordered, geometry.widthPt)
        groups = []
        i = 0
        while i < len(ordered):
            line = ordered[i]
            if i == start and opener:
                groups.append((True, opener))
                i += len(opener)
                continue
            if line.hint in ("chapter-title", "part-title") and (
                count := title_lines(ordered, i)
            ):
                groups.append((True, ordered[i : i + count]))
                i += count
                continue
            i += 1
            level = (
                (
                    line.hint in STARTS
                    or line.hint in (None, "candidate")
                    and heading(line, size)
                )
                and geometry.number not in front_pages
                and not line.running
            )
            if (
                groups
                and (
                    geometry.number not in front_pages
                    or (
                        front_pages[geometry.number] == "Copyright"
                        and groups[-1][1][-1].right - groups[-1][1][-1].left
                        > geometry.widthPt * 0.65
                    )
                )
                and not level
                and not groups[-1][0]
                and not line.figure
                and not line.running
                and not groups[-1][1][-1].figure
                and not groups[-1][1][-1].running
                and continuation(
                    groups[-1][1][-1],
                    line,
                    measure
                    if measure and geometry.widthPt * 0.6 < measure < geometry.widthPt
                    else None,
                    ragged=ragged,
                    leading=double,
                )
            ):
                groups[-1][1].append(line)
            else:
                groups.append((level, [line]))
        # Reflow consecutive lines of the same subtitle together. Keep the
        # final byline and the title artwork separate.
        if front_pages.get(geometry.number) == "Title page" and len(groups) > 3:
            subtitle = ordered[1:-1]
            if ordered[0].asset and all(
                not l.figure
                and abs(l.size - subtitle[0].size) < 0.5
                and l.words[0].font == subtitle[0].words[0].font
                for l in subtitle
            ):
                groups = [groups[0], (False, subtitle), groups[-1]]
        start_index = len(sections)
        body_left = min(
            (
                l.left
                for l in ordered
                if not l.figure
                and not l.running
                and not l.column
                and l.right - l.left > geometry.widthPt * 0.5
            ),
            default=None,
        )
        column_edges = {}
        for row in ordered:
            if row.figure or row.running:
                continue
            left_edge, right_edge = column_edges.get(row.column, (geometry.widthPt, 0))
            column_edges[row.column] = (
                min(left_edge, row.left),
                max(right_edge, row.right),
            )
        for group_index, (level, group) in enumerate(groups):
            if not recovery and group[0].hint != "verse":
                group, dropped = join_words(group, joiner, stats)
                stats["hyphens"] += dropped
            first = group[0]
            ident = f"{first.page}-{first.index}"
            ref = f"page{first.page}#block{first.index}"
            left = min(l.left for l in group)
            top = min(l.top for l in group)
            bounds = Bounds(
                page=first.page,
                xPt=left,
                yPt=top,
                widthPt=max(l.right for l in group) - left,
                heightPt=max(l.bottom for l in group) - top,
            )
            front_type = front_pages.get(first.page)
            if first.running:
                role = "margin"
            elif front_type == "Cover":
                role = "cover"
            elif front_type == "Title page":
                role = (
                    "title-art"
                    if first.asset
                    else first.hint
                    if first.hint
                    else "author-name"
                    if group[-1].index == ordered[-1].index
                    else "subtitle"
                )
            elif front_type == "Copyright":
                role = "imprint"
            elif front_type and first.hint:
                role = first.hint
            elif first.table:
                role = "ruled-table"
            elif first.asset:
                role = (
                    "page-image"
                    if first.page in stats["imagePages"]
                    else "ornament"
                    if first.asset in decorative
                    else "illustration"
                )
            elif divider:
                role = "division"
            elif level:
                role = "chapter-title" if first.page in illustrated else "section-title"
            else:
                role = "prose" if not first.ocr else "scan"
            if role == "prose" and body_left is not None and not first.column:
                inset = first.left - body_left
                if (
                    0.85 * body_size <= inset <= 2 * body_size
                    and len(group) > 1
                    and abs(group[1].left - body_left) < 2
                ):
                    role = "indented"
                elif group_index + 1 < len(groups):
                    following = groups[group_index + 1][1][0]
                    if following.asset in decorative or (
                        not following.figure
                        and not groups[group_index + 1][0]
                        and 0 <= following.top - group[-1].bottom < 0.4 * body_size
                    ):
                        role = "compact"
            split_label = (
                not recovery
                and level
                and len(group) > 1
                and (
                    divider
                    or (first.text.lower() + " ").startswith(("part ", "chapter "))
                    or first.text.lower() == "introduction"
                )
            )
            if split_label and (first.text.lower() + " ").startswith("part "):
                role = "part-title"
            title_line = group[1] if split_label else first
            family = family_name(title_line.words[0].font) or None
            point_size = (
                round(first.size / body_size * 12, 1) if not first.figure else None
            )
            prose = role in PROSE and first.hint in (None, "paragraph")
            last = group[-1]
            edges = column_edges.get(last.column, (0, geometry.widthPt))
            if not recovery and previous and prose and not level:
                block, tail, tail_edges = previous
                moved = tail.page != first.page or tail.column != first.column
                inset = (
                    len(group) > 1
                    and first.left - group[1].left > 0.5 * first.size
                    or first.left - edges[0] > 0.5 * first.size
                )
                if (
                    moved
                    and inset
                    and joiner.decide(tail.words[-1].text, first.words[0].text)
                    == "join"
                ):
                    inset = False
                if moved and flows(tail, first, tail_edges, inset):
                    stats["joinedPages"] += tail.page != first.page
                    drops = close_up(tail, first, joiner, stats)
                    if drops:
                        block.runs[-1].text = block.runs[-1].text[:-1]
                        stats["hyphens"] += drops
                    spans = runs(group)
                    if not first.words[0].glued:
                        if block.runs[-1].href:
                            block.runs.append(Run(text=" "))
                        else:
                            block.runs[-1].text += " "
                    head = spans[0]
                    if (block.runs[-1].marks, block.runs[-1].href) == (
                        head.marks,
                        head.href,
                    ):
                        block.runs[-1].text += head.text
                        spans = spans[1:]
                    block.runs.extend(spans)
                    previous = block, last, edges
                    continue
                if moved and not (tail.hint or first.hint or ENDING.search(tail.text)):
                    stats["uncertainBreaks"].append(first.page)
            if (prose or role in ("scan", "margin")) and abs(point_size - 12) < 0.6:
                point_size = (
                    max(11.5, min(12, round(body_size / 1.17 * 2) / 2))
                    if prose and measure
                    else 12
                )
            # A centered dedication and flush-left prose can share a font and size.
            # Preserve their placement independently of the template role.
            centered = (
                front_type in ("Title page", "Dedication", "Epigraph", "Contents")
                and first.hint
                and abs(first.left + first.right - geometry.widthPt)
                <= 0.04 * geometry.widthPt
            ) or (
                first.hint == "verse"
                and max(l.left for l in group) - left > first.size
                and all(
                    abs(l.left + l.right - geometry.widthPt) <= 0.04 * geometry.widthPt
                    for l in group
                )
            )
            spec = Style(
                sourceName=role,
                fontFamily=family,
                sizePt=point_size,
                lineHeight=leading if prose else None,
                alignment="center"
                if centered
                else "justify"
                if prose and measure
                else None,
            )
            signature = (role, family, point_size, spec.alignment)
            if signature not in style_keys:
                index = sum(k[0] == role for k in style_keys) + 1
                name = role if index == 1 else f"{role}-{index}"
                style_keys[signature] = name
                styles[name] = spec
            style = style_keys[signature]
            spans = []
            if not first.figure and (recovery or first.hint == "verse"):
                for line in group:
                    if spans:
                        spans.append(Run(**{"break": True}))
                    spans.extend(runs([line]))
            elif not first.figure:
                spans = runs(group)
            if (
                front_pages.get(first.page) == "Title page"
                and len(first.words) > 4
                and all(len(w.text) == 1 and w.text.isupper() for w in first.words)
            ):
                gaps = [b.left - a.right for a, b in zip(first.words, first.words[1:])]
                if max(gaps) > 1.6 * median(gaps) and len(spans) == 1:
                    spans[0].text = "".join(
                        (" " if i and gaps[i - 1] > 1.6 * median(gaps) else "")
                        + word.text
                        for i, word in enumerate(first.words)
                    )
                    warn(
                        "tracking",
                        first.page,
                        "The title is spaced letter by letter. Check that its words are separated correctly.",
                    )
            if split_label:
                label_family = family_name(first.words[0].font) or None
                if label_family not in label_styles:
                    key = (
                        "section-label"
                        if not label_styles
                        else f"section-label-{len(label_styles) + 1}"
                    )
                    label_styles[label_family] = key
                    styles[key] = Style(
                        sourceName="PDF section label", fontFamily=label_family
                    )
                spans = runs(group[:1])
                for span in spans:
                    span.style = label_styles[label_family]
                spans[-1].text += " "
                spans += runs(group[1:])
            front = (
                front_pages.get(first.page)
                if start < len(ordered) and first.index == ordered[start].index
                else None
            )
            starts_section = bool((level and not divider) or not sections or front)
            anchor = {
                "Title page": "title-page",
                "Cover": "cover",
                "Copyright": "copyright",
            }.get(front, f"section-{ident}")
            if starts_section:
                if anchor in anchors:
                    anchor = f"section-{ident}"
                anchors.add(anchor)
            hint = first.hint
            semantic = None if hint in ("paragraph", "candidate") else hint
            if level and not divider and not semantic:
                semantic = (
                    "part-title"
                    if first.text.lower().startswith("part ")
                    else "chapter-title"
                )
            if front_type == "Copyright" and not first.running:
                semantic = "copyright"
            sublevel = {"section-title": 2, "subheading": 3}.get(hint)
            block = Block(
                id=anchor if starts_section or hint == "candidate" else f"b{ident}",
                type="table"
                if first.table
                else "image"
                if first.asset
                else "heading"
                if level or sublevel
                else {
                    "scene-break": "sceneBreak",
                    "verse": "verse",
                    "quote": "quote",
                    "caption": "caption",
                }.get(hint, "paragraph"),
                level=2 if divider else 1 if level else sublevel,
                wordRole=semantic,
                style=style,
                assetId=first.asset,
                sourceRef=ref,
                bounds=bounds,
                runs=spans,
                rows=cells(first, ident, joiner, stats) if first.table else [],
            )
            if hint == "candidate" and not level:
                candidates.add(block.id)
            previous = (
                (block, last, edges)
                if prose and geometry.number not in front_pages
                else None
            )
            if starts_section:
                if level:
                    warn(
                        "inferred_heading",
                        first.page,
                        f"“{first.text}” was read as a chapter heading.",
                    )
                sections.append(
                    Section(
                        id=f"c{len(sections) + 1}",
                        role=STARTS.get(semantic, "chapter") if level else "front",
                        sourceRef=ref,
                        blocks=[],
                    )
                )
                toc.append(
                    Node(
                        label=" ".join(l.text for l in group)
                        if level
                        else front or meta.title,
                        target=block.id,
                    )
                )
            sections[-1].blocks.append(block)
            if sublevel and first.evidence and not starts_section:
                branch = toc[-1].children
                if sublevel == 3 and branch:
                    branch = branch[-1].children
                branch.append(
                    Node(label=" ".join(l.text for l in group), target=block.id)
                )
        if (
            not recovery
            and front_pages.get(geometry.number) == "Copyright"
            and len(sections) > start_index
        ):
            sections[-1].blocks = structure_imprint(sections[-1].blocks, styles)
    if not sections:
        raise Refusal("pdf_no_text", "Only running matter was found.")
    if stats["uncertainHyphens"]:
        n = stats["uncertainHyphens"][0]
        warn(
            "pdf_hyphen",
            n,
            f"We kept the printed hyphen where a word could have two spellings, starting on PDF page {n}.",
        )
    if stats["uncertainBreaks"]:
        n = stats["uncertainBreaks"][0]
        warn(
            "pdf_paragraph",
            n,
            f"We kept a paragraph break where the next page or column was unclear, starting on PDF page {n}.",
        )
    source = source.model_copy(
        update={
            "inventory": {
                "pages": len(source.pages),
                "nativeCells": stats["nativeWords"],
                "recognizedWords": stats["ocrWords"],
                "picturePages": len(stats["imagePages"]),
                "removedMargins": sum(
                    item["removed"] for item in stats["runningMatter"]
                ),
                "retainedPictures": sum(bool(line.asset) for line in inventory),
                "removedHyphens": stats["hyphens"],
            }
        }
    )
    book = Book(
        source=source,
        metadata=meta,
        styles=styles,
        sections=sections,
        assets=assets,
        toc=toc,
        warnings=warnings,
    )
    book._files = files
    if recovery:
        stats["elementCounts"] = element_counts(book)
    else:
        analyze(book, stats, candidates)
    # Require each within-line word boundary even when lines are rewrapped.
    boundaries = set()
    offset = 0
    for line in inventory:
        if line.asset:
            continue
        for j, word in enumerate(line.words):
            if (
                j
                and not word.glued
                and not word.raised
                and not (
                    front_pages.get(line.page) == "Copyright"
                    and line.words[j - 1].text.lower().endswith("www.")
                )
                and word.left - line.words[j - 1].right > word.size * 0.12
            ):
                boundaries.add(offset)
            offset += sum(not c.isspace() for c in word.text)
    if boundaries:
        offset = 0
        if stats["hyphens"]:
            # Map the original offsets through only the verified hyphen removals.
            shifted = set()
            actual = iter(book_items(book))
            current = next(actual, None)
            pos = removed = 0
            for value, end in source_items(inventory):
                if pos in boundaries:
                    shifted.add(pos - removed)
                if value == current:
                    current = next(actual, None)
                elif end and value[0] in HYPHENS:
                    removed += 1
                if len(value) == 3:
                    pos += 1
            boundaries = shifted
        for block in book.blocks():
            space = True
            for run in block.runs:
                for char in run.text or " ":
                    if char.isspace():
                        space = True
                    else:
                        if offset in boundaries and not space:
                            raise Refusal("content_check", "Missing PDF word boundary")
                        offset += 1
                        space = False
    if not same_words(source_items(inventory), book_items(book), stats["hyphens"]):
        raise Refusal(
            "content_check",
            "PDF text, emphasis, link or picture mismatch. Review original.",
        )
    stats["linkedNotes"] = link_printed_notes(book) if not recovery else 0
    stats["retainedWords"] = sum(len(l.words) for l in inventory if not l.asset)
    stats["reviewRequired"] = bool(book.warnings)
    return book, stats


def raised(run):
    return "superscript" in run.marks


NOTE_START = re.compile(r"^(?:\[(\d{1,3})\]\s+|([*†‡§]|\*\*)\s*(?=\S))")
NOTE_REFERENCE = re.compile(r"\[(\d{1,3})\]|(?<=[^\s*])(\*\*|[*†‡§])(?=\s|$)")
ENDNOTE = re.compile(r"^\[?(\d{1,3})(?:[.\])]\s*|\s+|$)")


def note_label(block):
    """The number or symbol that opens a printed note, if any."""
    first = block.runs[0].text or ""
    if raised(block.runs[0]) and len(block.runs) > 1:
        return first.strip() if re.fullmatch(r"\d{1,3}\s*|[*†‡§]+\s*", first) else None
    match = NOTE_START.match(first)
    return match and (match[1] or match[2])


def join_continued_notes(book, notes, size):
    """Move a note's last lines from the foot of the next page back into it."""
    last = {}
    for (page, _), blocks in notes.items():
        for block in blocks:
            if page not in last or block.bounds.yPt > last[page].bounds.yPt:
                last[page] = block
    for section in book.sections:
        for block in list(section.blocks):
            if block.type != "paragraph" or not block.bounds or not block.runs:
                continue
            page = block.bounds.page
            note = last.get(page - 1)
            text = "".join(r.text or "" for r in block.runs)
            if (
                note is None
                or block is note
                or note.type != "note"
                or note not in section.blocks
                or block.bounds.yPt < book.source.pages[page - 1].heightPt * 0.72
                or not re.match(r"[a-z]", text)
                or abs(size(block) - size(note)) > 0.3
                or re.search(r"[.!?][\"'”’)]*\s*$", note.runs[-1].text or "")
                # Only the first small line at the foot can continue the note.
                or any(
                    other is not block
                    and other.bounds
                    and other.bounds.page == page
                    and other.bounds.yPt < block.bounds.yPt
                    and abs(size(other) - size(note)) <= 0.3
                    for other in section.blocks
                )
            ):
                continue
            tail = note.runs[-1]
            if not (tail.text or "").endswith((" ", "-")):
                note.runs[-1] = tail.model_copy(update={"text": tail.text + " "})
            note.runs = [*note.runs, *block.runs]
            section.blocks.remove(block)


def link_printed_notes(book):
    """Link each unambiguous number or symbol to its footnote or endnote."""
    references = defaultdict(list)
    notes = defaultdict(list)
    endnotes = defaultdict(list)

    def size(block):
        return book.styles[block.style].sizePt or 12 if block.style else 12

    def collect(block, outer):
        page = outer.bounds.page
        for run in block.runs:
            if raised(run) and not run.href:
                if match := re.fullmatch(r"(\d{1,3}|[*†‡§]+)\s*", run.text or ""):
                    references[page, match[1]].append((outer, run, match))
            elif run.text and not run.href and not run.target:
                for match in NOTE_REFERENCE.finditer(run.text):
                    key = page, match[1] or match[2]
                    references[key].append((outer, run, match))

    listing = False
    for section in book.sections:
        for block in section.blocks:
            text = "".join(r.text or "" for r in block.runs).strip()
            if block.type == "heading":
                if text.casefold() in {"notes", "endnotes"}:
                    listing = True
                elif block.level == 1:
                    listing = False
            if block.type == "table" and block.bounds:
                for row in block.rows:
                    for cell in row:
                        for inner in cell.blocks:
                            collect(inner, block)
            if block.type != "paragraph" or not block.bounds or not block.runs:
                continue
            if listing:
                if (match := ENDNOTE.match(text)) and len(text) > match.end():
                    endnotes[match[1]].append(block)
                continue
            page = block.bounds.page
            foot = book.source.pages[page - 1].heightPt * 0.72
            label = note_label(block)
            if label and block.bounds.yPt >= foot:
                notes[page, label].append(block)
                continue
            collect(block, block)
    changes = defaultdict(list)

    def link(reference, target, role):
        _, run, match = reference
        target.type = "note"
        target.wordRole = role
        changes[id(run)].append((match, target.id))

    linked = set()
    for key, targets in notes.items():
        if len(targets) != 1 or len(references[key]) != 1:
            continue
        target = targets[0]
        block = references[key][0][0]
        if block.bounds.yPt >= target.bounds.yPt or (
            # Cell text has no size of its own.
            block.type != "table" and size(target) >= size(block)
        ):
            continue
        link(references[key][0], target, "footnotes")
        linked.add(key)
    # Endnotes match across the book, so a number used in two chapters stays plain.
    everywhere = defaultdict(list)
    for key, found in references.items():
        if key not in linked:
            everywhere[key[1]] += found
    for label, targets in endnotes.items():
        if len(targets) == len(everywhere[label]) == 1:
            link(everywhere[label][0], targets[0], "endnotes")
    join_continued_notes(book, notes, size)
    return link_runs(book, changes)


def source_items(lines):
    """Stream marked characters and pictures in page order, including table cells."""
    for line in lines:
        if line.asset:
            yield ("image", line.asset), False
            continue
        for word in line.words:
            marks = tuple(word.emphasis())
            for i, char in enumerate(word.text):
                if not char.isspace():
                    end = word is line.words[-1] and i == len(word.text) - 1
                    yield (char, marks, word.href), end


def book_items(book):
    for block in book.blocks():
        if block.assetId:
            yield ("image", block.assetId)
        for run in block.runs:
            marks = tuple(run.marks)
            for char in run.text or "":
                if not char.isspace():
                    yield char, marks, run.href


def same_words(expected, actual, hyphens):
    """Allow exactly the counted line-end hyphens to be missing, and nothing else."""
    actual = iter(actual)
    current = next(actual, None)
    if isinstance(expected, str):
        expected = ((c, True) for c in expected)
    for value, end in expected:
        if value == current:
            current = next(actual, None)
        elif end and hyphens and value[0] in HYPHENS:
            hyphens -= 1
        else:
            return False
    return current is None and not hyphens


def cells(line, ident, joiner, stats):
    rows = []
    for r, row in enumerate(line.table):
        bold = all(
            re.search("bold|black", w.font, re.IGNORECASE)
            for content, _, _ in row
            for inner in content
            for w in inner.words
        ) and any(content for content, _, _ in row)
        result = []
        for c, (content, tall, wide) in enumerate(row):
            if not stats.get("recovery"):
                content, dropped = join_words(content, joiner, stats)
                stats["hyphens"] += dropped
            inner = Block(
                id=f"cell{ident}-{r}-{c}",
                type="paragraph",
                sourceRef=f"page{line.page}#block{line.index}",
                runs=runs(content),
            )
            result.append(
                Cell(blocks=[inner], rowSpan=tall, colSpan=wide, header=bold and not r)
            )
        rows.append(result)
    return rows
