"""Recover an ordered stack of text runs and transparent artwork from a PDF page."""

import ctypes as ct
import re
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from functools import lru_cache
from hashlib import sha256
from io import BytesIO
from math import isfinite

import pypdfium2.raw as r
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageFont, ImageOps
from pypdf import PdfWriter
from pypdf._cmap import get_encoding
from pypdf.generic import NameObject, StreamObject
from pypdfium2 import PdfDocument, PdfiumError

from .fonts import permissions


@dataclass(frozen=True)
class Run:
    text: str
    x: str
    y: str
    size: str
    color: str
    family: str
    style: str


@dataclass(frozen=True)
class Shapes:
    """One line of letter outlines. Glyphs and their x use 1/1000 of the font size."""

    glyphs: tuple[tuple[str, int], ...]
    y: str
    width: str
    height: str
    color: str


@dataclass
class Art:
    image: Image.Image
    x: int
    y: int


# PDFium marks a hyphen at a line end with a control character.
HYPHEN = {"\x02": "-"}


def number(value):
    if not isfinite(value) or abs(value) > 100_000:
        raise ValueError("Invalid coordinates")
    return f"{value:.3f}".rstrip("0").rstrip(".")


def font_data(stream, resource):
    """Repair a PDF subset's code-based cmap only with an explicit Unicode map."""
    raw = stream.get_data()
    if len(raw) > 4_000_000:
        raise ValueError("Large font")
    font = TTFont(BytesIO(raw), recalcTimestamp=False)
    permissions(font["OS/2"].fsType)
    cmap = font.getBestCmap() if "cmap" in font else None
    if not cmap:
        _, mapping = get_encoding(resource)
        cmap = {}
        if (
            resource["/Subtype"] == "/TrueType"
            and "cmap" in font
            and len(font["cmap"].tables) == 1
        ):
            codes = font["cmap"].tables[0].cmap
        elif resource.get("/Encoding") == "/Identity-H":
            child = resource["/DescendantFonts"][0].get_object()
            if child.get("/CIDToGIDMap", "/Identity") != "/Identity":
                raise ValueError("Non-identity glyph mapping")
            codes = dict(enumerate(font.getGlyphOrder()))
        else:
            raise ValueError("No usable Unicode map")
        for code, char in mapping.items():
            if (
                len(code) == len(char) == 1
                and char.isprintable()
                and ord(code) in codes
            ):
                glyph = codes[ord(code)]
                if cmap.setdefault(ord(char), glyph) != glyph:
                    raise ValueError("Conflicting glyphs")
    if "glyf" in font:
        glyf = font["glyf"]
        cmap = {c: g for c, g in cmap.items() if c == 32 or glyf[g].numberOfContours}
    elif "CFF " not in font:
        raise ValueError("Unsupported font")
    if not cmap:
        raise ValueError("Empty font")
    FontBuilder(font=font).setupCharacterMap(cmap)
    out = BytesIO()
    font.save(out)
    data = out.getvalue()
    ImageFont.truetype(BytesIO(data), 16)
    return data, frozenset(cmap), "otf" if "CFF " in font else "ttf"


class Faces:
    def __init__(self):
        self.files = {}
        self.cache = {}
        self.letters = {}
        self.budget = 12_000_000

    def resolve(self, face, resources, text):
        name = face.get_base_name().split("+")[-1]
        if not face.is_embedded:
            family = {
                "Helvetica": "sans-serif",
                "Times": "serif",
                "Courier": "monospace",
            }.get(name.split("-")[0])
            if not family or not text.isascii():
                return None
            style = ("font-weight:bold;" if "Bold" in name else "") + (
                "font-style:italic;" if re.search("Italic|Oblique", name) else ""
            )
            return family, style
        matches = [
            f
            for f in resources
            if str(f.get("/BaseFont", "")).split("+")[-1].lstrip("/") == name
        ]
        if len(matches) != 1:
            return None
        resource = matches[0]
        key = id(resource)
        if key not in self.cache:
            if len(self.cache) >= 64:
                return None
            self.cache[key] = None
            child = (
                resource["/DescendantFonts"][0].get_object()
                if resource.get("/DescendantFonts")
                else resource
            )
            descriptor = child["/FontDescriptor"]
            stream = (
                descriptor.get("/FontFile2") or descriptor.get("/FontFile3")
            ).get_object()
            data, cmap, ext = font_data(stream, resource)
            family = "face" + sha256(data).hexdigest()[:20]
            if family not in self.files:
                if len(data) > self.budget:
                    return None
                self.files[family] = (data, ext)
                self.budget -= len(data)
            self.cache[key] = family, cmap
        match = self.cache[key]
        if match and all(ord(c) in match[1] for c in text):
            return match[0], ""
        return None


def letter(font, char, cache):
    """The outline of one letter as SVG path data, or None without a usable one."""
    key = address(font.raw), font.get_base_name(), char
    if key in cache:
        return cache[key]
    cache[key] = None
    # PDFium returns thousandths of the size asked for.
    path = r.FPDFFont_GetGlyphPath(font.raw, ord(char), 1000.0)
    count = r.FPDFGlyphPath_CountGlyphSegments(path) if path else 0
    if not 0 < count <= 2000:
        return None
    parts, curve = [], 0
    for i in range(count):
        segment = r.FPDFGlyphPath_GetGlyphPathSegment(path, i)
        x, y = ct.c_float(), ct.c_float()
        kind = r.FPDFPathSegment_GetType(segment)
        if kind not in (0, 1, 2) or not r.FPDFPathSegment_GetPoint(segment, x, y):
            return None
        point = f"{round(x.value * 1000)} {round(y.value * 1000)}"
        if kind == r.FPDF_SEGMENT_BEZIERTO:
            parts.append(("C" if curve % 3 == 0 else " ") + point)
            curve += 1
        else:
            parts.append(("M" if kind == r.FPDF_SEGMENT_MOVETO else "L") + point)
    if curve % 3:
        return None
    cache[key] = "".join(parts) + "Z"
    return cache[key]


@lru_cache(4096)
def pdf_path(d):
    """Put each SVG command after its numbers, as PDF expects."""
    return re.sub(
        r"([MLC])([^MLCZ]+)",
        lambda m: f"{m[2]} {m[1].lower()}\n",
        d.removesuffix("Z"),
    )


def draw_shapes(shapes, page, scale):
    """Render the exact outlines that will be published, away from the source."""
    ops = []
    left, bottom, right, top = page.get_bbox()
    for shape in shapes:
        w, h = float(shape.width) / scale, float(shape.height) / scale
        y = top - bottom - float(shape.y) / scale
        for d, x in shape.glyphs:
            place = f"q {w:.8f} 0 0 {h:.8f} {x * w:.5f} {y:.5f} cm\n"
            ops.append(f"{place}{pdf_path(d)}f Q\n")
    writer = PdfWriter()
    sheet = writer.add_blank_page(right - left, top - bottom)
    content = StreamObject()
    content.set_data("".join(ops).encode())
    sheet[NameObject("/Contents")] = writer._add_object(content)
    buffer = BytesIO()
    writer.write(buffer)
    with PdfDocument(buffer.getvalue()) as pdf, closing(pdf[0]) as copy:
        return raster(copy, scale, True)


def spread(image, pick):
    """The lightest or darkest value of each pixel and its eight neighbors."""
    # Shifting the whole picture is many times faster than Pillow's rank filter.
    # A shift wraps around, so work with a copied edge and cut it off again.
    image = ImageOps.expand(image, 1)
    w, h = image.size
    for target, source in (
        ((0, 0), (0, 1, w, 2)),
        ((0, h - 1), (0, h - 2, w, h - 1)),
        ((0, 0), (1, 0, 2, h)),
        ((w - 1, 0), (w - 2, 0, w - 1, h)),
    ):
        image.paste(image.crop(source), target)
    for x, y in (1, 0), (0, 1):
        sides = [ImageChops.offset(image, x * s, y * s) for s in (1, -1)]
        image = pick(pick(image, sides[0]), sides[1])
    return image.crop((1, 1, w - 1, h - 1))


def ink_gaps(a, b, tolerance=96):
    """Marks where two pictures differ by more than smoothing within one pixel."""
    gaps = Image.new("L", a.size)
    for one, other in (a, b), (b, a):
        over = ImageChops.subtract(one, spread(other, ImageChops.lighter))
        under = ImageChops.subtract(spread(other, ImageChops.darker), one)
        for band in (*over.split(), *under.split()):
            gaps = ImageChops.lighter(gaps, band)
    return gaps.point(lambda v: 255 if v > tolerance else 0)


def same_ink(a, b):
    return a.size == b.size and not ink_gaps(a, b).getbbox()


def sides(page):
    """Whether words stand left and right of the middle. None if a line runs over it."""
    left, _, right, _ = page.get_bbox()
    middle, slack = (left + right) / 2, (right - left) / 1000
    textpage = page.get_textpage()
    try:
        if textpage.count_chars() > 20_000:
            return None
        found = [False, False]
        start = end = base = None
        spaced = False
        edge = r.FS_RECTF()
        for index in range(textpage.count_chars()):
            char = chr(r.FPDFText_GetUnicode(textpage, index))
            if char.isspace() or r.FPDFText_IsGenerated(textpage, index):
                spaced = True
                continue
            if not r.FPDFText_GetLooseCharBox(textpage, index, edge):
                continue
            height = edge.top - edge.bottom
            # A word space keeps the line together. A gutter or a new line does not.
            if start is None or (
                spaced
                and (
                    abs(edge.bottom - base) > height / 2
                    or max(edge.left - end, start - edge.right) > 0.6 * height
                )
            ):
                start, end = edge.left, edge.right
            start, end, base = min(start, edge.left), max(end, edge.right), edge.bottom
            spaced = False
            if start < middle - slack and end > middle + slack:
                return None
            found[edge.left >= middle - slack] = True
        return tuple(found)
    finally:
        textpage.close()


def address(pointer):
    return ct.cast(pointer, ct.c_void_p).value


def origins(textpage):
    by_object = defaultdict(list)
    if textpage.count_chars() > 20_000:
        raise ValueError("Dense page")
    for index in range(textpage.count_chars()):
        if r.FPDFText_IsGenerated(textpage, index):
            continue
        obj = r.FPDFText_GetTextObject(textpage, index)
        x, y = ct.c_double(), ct.c_double()
        if obj and r.FPDFText_GetCharOrigin(textpage, index, x, y):
            char = chr(r.FPDFText_GetUnicode(textpage, index))
            by_object[address(obj)].append((HYPHEN.get(char, char), x.value, y.value))
    return by_object


def artwork_words(textpage, live_objects, box, scale):
    """Lines that stay in the artwork, with their places, for a search layer."""
    lines, parts, edges = [], [], []

    def flush():
        text = " ".join("".join(parts).split())
        if text and edges:
            left, top = min(e[0] for e in edges), max(e[1] for e in edges)
            size = top - min(e[2] for e in edges)
            places = left - box[0], box[3] - top, size
            lines.append((text, *(round(v * scale) for v in places)))
        parts.clear()
        edges.clear()

    for index in range(textpage.count_chars()):
        char = chr(r.FPDFText_GetUnicode(textpage, index))
        if r.FPDFText_IsGenerated(textpage, index):
            if char in "\r\n":
                flush()
            else:
                parts.append(" ")
            continue
        obj = r.FPDFText_GetTextObject(textpage, index)
        if not obj or address(obj) in live_objects:
            flush()
            continue
        char = HYPHEN.get(char, char)
        edge = r.FS_RECTF()
        if (
            r.FPDFText_HasUnicodeMapError(textpage, index) == 1
            or not re.match(r"[\t\x20-\ud7ff\ue000-\ufffd]", char)
            or not r.FPDFText_GetLooseCharBox(textpage, index, edge)
            or edge.right <= box[0]
            or edge.left >= box[2]
            or edge.top <= box[1]
            or edge.bottom >= box[3]
        ):
            continue
        parts.append(char)
        edges.append((edge.left, edge.top, edge.bottom))
    flush()
    return lines


def live(obj, chars, faces, resources, box, scale, shapes):
    """Leave unsupported shaping, clipping, transforms and painted effects intact.

    Type that cannot be embedded or is stretched becomes outlines if allowed.
    """
    # PDFium may leave out a space at the end, which prints nothing.
    text = "".join(v[0] for v in chars)
    stored = obj.extract().replace("\x02", "-")
    a, b, c, d, _, _ = obj.get_matrix().get()
    if (
        not chars
        or "".join(text.split()) != "".join(stored.split())
        or not text.isprintable()
        or not text.strip()
        or re.search(r"[^\x20-\u024f\u2000-\u206f\u20ac]", text)
        or r.FPDFTextObj_GetTextRenderMode(obj) != 0
        or r.FPDFClipPath_CountPaths(r.FPDFPageObj_GetClipPath(obj)) > 0
        or abs(b) + abs(c) > 0.001
        or min(a, d) <= 0
        or any(abs(v[2] - chars[0][2]) > 0.1 for v in chars)
    ):
        return None
    colors = [ct.c_uint() for _ in range(4)]
    if not r.FPDFPageObj_GetFillColor(obj, *colors) or colors[3].value != 255:
        return None
    color = "#" + "".join(f"{v.value:02x}" for v in colors[:3])
    y = number((box[3] - chars[0][2]) * scale)
    face = None
    if abs(a - d) <= 0.001:
        try:
            face = faces.resolve(obj.get_font(), resources, text)
        except Exception:  # noqa: BLE001 - font decoders raise format-specific errors
            face = None
    if face:
        x = " ".join(number((v[1] - box[0]) * scale) for v in chars)
        size = number(obj.get_font_size() * a * scale)
        return Run(text, x, y, size, color, *face)
    width, height = (obj.get_font_size() * v * scale / 1000 for v in (a, d))
    if not shapes or min(width, height) <= 0:
        return None
    font = obj.get_font()
    glyphs = []
    for char, x, _ in chars:
        if char.isspace():
            continue
        outline = letter(font, char, faces.letters)
        if not outline:
            return None
        glyphs.append((outline, round((x - box[0]) * scale / width)))
    return Shapes(tuple(glyphs), y, f"{width:.6f}", f"{height:.6f}", color)


def raster(page, scale, transparent=False):
    bitmap = page.render(
        scale=scale, fill_color=(0, 0, 0, 0) if transparent else (255, 255, 255, 255)
    )
    try:
        return bitmap.to_pil().convert("RGBA" if transparent else "RGB")
    finally:
        bitmap.close()


def only_plain_links(source):
    """Links without an appearance of their own never change how a page looks."""
    notes = [ref.get_object() for ref in source.get("/Annots") or ()]
    return all(
        isinstance(note, dict) and note.get("/Subtype") == "/Link" and "/AP" not in note
        for note in notes
    )


class TooManyLayers(ValueError):
    pass


class WrongShapes(ValueError):
    def __init__(self, objects):
        super().__init__("Letter outlines differ")
        self.objects = objects


def activate(objects, active):
    for obj in objects:
        if not r.FPDFPageObj_SetIsActive(obj, active):
            raise ValueError("Cannot isolate objects")


def unprinted(page, objects):
    """Text objects that hold only spaces and really leave the page untouched."""
    blank = [
        obj
        for obj in objects
        if obj.type == r.FPDF_PAGEOBJ_TEXT and not obj.extract().strip()
    ]
    if not blank:
        return set()
    activate(objects, False)
    try:
        # A wrong character map can also turn printed letters into spaces.
        activate(blank, True)
        ink = raster(page, 1, True).getbbox()
    finally:
        activate(objects, True)
    return set() if ink else {address(obj.raw) for obj in blank}


def inspect_groups(page, source, faces, scale=1, shapes=True, rejected=()):
    """Apply identical font, visibility and geometry rules in analysis and export."""
    try:
        return stack(page, source, faces, scale, shapes, rejected)
    except TooManyLayers:
        if not shapes:
            raise
        # Outlines split the artwork around them. Without them it may still fit.
        return stack(page, source, faces, scale, False, ())


def stack(page, source, faces, scale, shapes, rejected):
    if (
        page.get_rotation()
        or not only_plain_links(source)
        or r.FPDFPage_CountObjects(page) > 4000
    ):
        raise ValueError("Complex page")
    resources = source.get("/Resources")
    fonts = resources.get_object().get("/Font") if resources else None
    resources = (
        [ref.get_object() for ref in fonts.get_object().values()] if fonts else []
    )
    textpage = page.get_textpage()
    try:
        objects = list(page.get_objects(max_depth=1, textpage=textpage))
        for obj in objects:
            active = ct.c_int()
            if not r.FPDFPageObj_GetIsActive(obj, active) or not active.value:
                raise ValueError("Hidden objects")
        chars = origins(textpage)
        spaces = unprinted(page, objects)
        groups = []
        # Words inside nested forms stay with the enclosing artwork.
        painted_text = len(chars.keys() - {address(obj.raw) for obj in objects})
        for obj in objects:
            if address(obj.raw) in spaces:
                continue
            run = None
            if obj.type == r.FPDF_PAGEOBJ_TEXT:
                run = live(
                    obj,
                    chars[address(obj.raw)],
                    faces,
                    resources,
                    page.get_bbox(),
                    scale,
                    shapes and address(obj.raw) not in rejected,
                )
                painted_text += run is None
            # Keep bitmap illustrations independent, including overlapping photos.
            kind = (
                "text"
                if run
                else "image"
                if obj.type == r.FPDF_PAGEOBJ_IMAGE
                else "paint"
            )
            if not groups or kind == "image" or groups[-1][0] != kind:
                groups.append((kind, [], []))
            groups[-1][1].append(obj)
            if run:
                groups[-1][2].append(run)
        if len(groups) > 24:
            raise TooManyLayers("Layer budget")
        words = ()
        if painted_text or any(isinstance(v, Shapes) for g in groups for v in g[2]):
            # Each object in a text group has one run, in the same order.
            shown = {
                address(obj.raw)
                for kind, members, runs in groups
                if kind == "text"
                for obj, run in zip(members, runs, strict=True)
                if isinstance(run, Run)
            }
            words = artwork_words(textpage, shown, page.get_bbox(), scale)
        return groups, painted_text, words
    finally:
        textpage.close()


def separate(page, source, faces, scale, reference):
    """Use letter outlines that match the page. Keep other lines in the artwork."""
    rejected = set()
    for shapes in (True, True, True, False):
        try:
            return recompose(page, source, faces, scale, reference, shapes, rejected)
        except (ValueError, PdfiumError) as exc:
            if not shapes:
                raise
            activate(page.get_objects(max_depth=1), True)
            if not isinstance(exc, WrongShapes):
                break
            rejected |= exc.objects
    return recompose(page, source, faces, scale, reference, False, ())


def wrong_shapes(page, pairs, gaps, scale):
    """Check the lines near a difference one by one. Blame all if none stands out."""
    near = []
    for obj, run in pairs:
        width, size = float(run.width), float(run.height) * 1000
        xs = [x * width for _, x in run.glyphs]
        area = (min(xs) - size, float(run.y) - 1.1 * size)
        area += (max(xs) + 1.5 * size, float(run.y) + 0.5 * size)
        if gaps.crop([round(v) for v in area]).getbbox():
            near.append((obj, run))
    activate([obj for obj, _ in pairs], False)
    wrong = []
    for obj, run in near:
        activate([obj], True)
        ink = raster(page, scale, True).getchannel("A")
        if not same_ink(ink, draw_shapes([run], page, scale).getchannel("A")):
            wrong.append(obj)
        activate([obj], False)
    return {address(obj.raw) for obj in wrong or [obj for obj, _ in pairs]}


def recompose(page, source, faces, scale, reference, shapes, rejected):
    """Paint groups in source order. Reject any stack that fails recomposition."""
    groups, painted_text, words = inspect_groups(
        page, source, faces, scale, shapes, rejected
    )
    objects = [obj for _, members, _ in groups for obj in members]
    if len(groups) * reference.width * reference.height > 80_000_000:
        raise ValueError("Layer budget")
    if not groups or len(groups) == 1 and not groups[0][2]:
        return [Art(reference, 0, 0)], painted_text, words
    activate(objects, False)
    result = []
    check = Image.new("RGBA", reference.size, "white")
    for _, members, runs in groups:
        activate(members, True)
        layer = raster(page, scale, True)
        outlined = [
            (obj, run)
            for obj, run in zip(members, runs, strict=bool(runs))
            if isinstance(run, Shapes)
        ]
        if outlined:
            alone = layer
            if len(outlined) < len(runs):
                activate(members, False)
                activate([obj for obj, _ in outlined], True)
                alone = raster(page, scale, True)
            drawn = draw_shapes([run for _, run in outlined], page, scale)
            gaps = ink_gaps(alone.getchannel("A"), drawn.getchannel("A"))
            if gaps.getbbox():
                raise WrongShapes(wrong_shapes(page, outlined, gaps, scale))
        activate(members, False)
        bounds = layer.getbbox()
        if runs and not bounds:
            raise ValueError("Invisible type")
        if not bounds:
            continue
        check.alpha_composite(layer)
        if runs:
            result.extend(runs)
        else:
            result.append(Art(layer.crop(bounds), *bounds[:2]))
    delta = ImageChops.difference(check.convert("RGB"), reference)
    if not result or any(hi > 12 for _, hi in delta.getextrema()):
        raise ValueError("Layer comparison failed")
    return result, painted_text, words
