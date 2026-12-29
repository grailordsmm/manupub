"""Recover an ordered stack of text runs and transparent artwork from a PDF page."""

import ctypes as ct
import re
from collections import defaultdict
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from math import isfinite

import pypdfium2.raw as r
from fontTools.fontBuilder import FontBuilder
from fontTools.ttLib import TTFont
from PIL import Image, ImageChops, ImageFont
from pypdf._cmap import get_encoding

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


@dataclass
class Art:
    image: Image.Image
    x: int
    y: int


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
            by_object[address(obj)].append(
                (chr(r.FPDFText_GetUnicode(textpage, index)), x.value, y.value)
            )
    return by_object


def live(obj, chars, faces, resources, box, scale):
    """Leave unsupported shaping, clipping, transforms and painted effects intact."""
    text = obj.extract()
    a, b, c, d, _, _ = obj.get_matrix().get()
    if (
        not chars
        or text != "".join(v[0] for v in chars)
        or not text.isprintable()
        or not text.strip()
        or re.search(r"[^\x20-\u024f\u2000-\u206f\u20ac]", text)
        or r.FPDFTextObj_GetTextRenderMode(obj) != 0
        or r.FPDFClipPath_CountPaths(r.FPDFPageObj_GetClipPath(obj)) > 0
        or abs(b) + abs(c) + abs(a - d) > 0.001
        or a <= 0
        or any(abs(v[2] - chars[0][2]) > 0.1 for v in chars)
    ):
        return None
    colors = [ct.c_uint() for _ in range(4)]
    if not r.FPDFPageObj_GetFillColor(obj, *colors) or colors[3].value != 255:
        return None
    try:
        face = faces.resolve(obj.get_font(), resources, text)
    except Exception:  # noqa: BLE001 - font decoders raise format-specific errors
        return None
    if not face:
        return None
    x = " ".join(number((v[1] - box[0]) * scale) for v in chars)
    y = number((box[3] - chars[0][2]) * scale)
    size = number(obj.get_font_size() * a * scale)
    return Run(
        text, x, y, size, "#" + "".join(f"{v.value:02x}" for v in colors[:3]), *face
    )


def raster(page, scale, transparent=False):
    bitmap = page.render(
        scale=scale, fill_color=(0, 0, 0, 0) if transparent else (255, 255, 255, 255)
    )
    try:
        return bitmap.to_pil().convert("RGBA" if transparent else "RGB")
    finally:
        bitmap.close()


def inspect_groups(page, source, faces, scale=1):
    """Apply identical font, visibility and geometry rules in analysis and export."""
    if (
        page.get_rotation()
        or source.get("/Annots")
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
        chars = origins(textpage)
        groups = []
        # Words inside nested forms stay with the enclosing artwork.
        painted_text = len(chars.keys() - {address(obj.raw) for obj in objects})
        for obj in objects:
            active = ct.c_int()
            if not r.FPDFPageObj_GetIsActive(obj, active) or not active.value:
                raise ValueError("Hidden objects")
            run = None
            if obj.type == r.FPDF_PAGEOBJ_TEXT:
                run = live(
                    obj,
                    chars[address(obj.raw)],
                    faces,
                    resources,
                    page.get_bbox(),
                    scale,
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
            raise ValueError("Layer budget")
        return groups, painted_text
    finally:
        textpage.close()


def separate(page, source, faces, scale, reference):
    """Paint groups in source order. Reject any stack that fails recomposition."""
    groups, painted_text = inspect_groups(page, source, faces, scale)
    objects = [obj for _, members, _ in groups for obj in members]
    if len(groups) * reference.width * reference.height > 80_000_000:
        raise ValueError("Layer budget")
    if not groups or len(groups) == 1 and not groups[0][2]:
        return [Art(reference, 0, 0)], painted_text
    for obj in objects:
        if not r.FPDFPageObj_SetIsActive(obj, False):
            raise ValueError("Cannot isolate objects")
    result = []
    check = Image.new("RGBA", reference.size, "white")
    for _, members, runs in groups:
        for obj in members:
            if not r.FPDFPageObj_SetIsActive(obj, True):
                raise ValueError("Cannot activate layer")
        layer = raster(page, scale, True)
        for obj in members:
            if not r.FPDFPageObj_SetIsActive(obj, False):
                raise ValueError("Cannot isolate layer")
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
    return result, painted_text
