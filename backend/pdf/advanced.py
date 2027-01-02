"""Layered fixed-layout EPUB 3 for illustrated PDF books."""

from contextlib import closing
from hashlib import sha256
from io import BytesIO
from time import monotonic
from zipfile import ZIP_DEFLATED, ZipFile

import pypdfium2 as pdfium
from lxml import etree as ET

from ..epub import NS, accessibility, document, package_parts, page, write_container
from ..layouts import FEW, is_recipe
from ..quality import qualify
from ..reasons import Refusal
from . import panels as comic
from .fixed import LIMIT, navigation, printed_lines
from .layers import (
    Art,
    Faces,
    Run,
    Shapes,
    inspect_groups,
    raster,
    separate,
    sides,
)
from .source import png, render

# A conversion may take 300 seconds. Leave room for the other pages and checks.
LAYER_SECONDS = 150
# The EPUB checks refuse packages over 100 MB once unpacked.
UNPACKED = 95_000_000
SVG = "http://www.w3.org/2000/svg"
XLINK = "http://www.w3.org/1999/xlink"
CSS = (
    """
html,body { margin:0; padding:0; overflow:hidden; background:white; }
body { position:relative; }
svg { display:block; transform-origin:0 0; }
text { white-space:pre; font-kerning:none; font-variant-ligatures:none; }
.page-text p { position:absolute; margin:0; color:transparent; white-space:pre; }
"""
    + comic.CSS
)


def binding(reader):
    prefs = reader.root_object.get("/ViewerPreferences")
    prefs = prefs.get_object() if prefs else {}
    rtl = isinstance(prefs, dict) and prefs.get("/Direction") == "/R2L"
    layout = str(reader.root_object.get("/PageLayout"))
    if layout not in (
        "/TwoPageLeft",
        "/TwoPageRight",
        "/TwoColumnLeft",
        "/TwoColumnRight",
    ):
        return "rtl" if rtl else None, None
    return "rtl" if rtl else "ltr", "left" if layout.endswith("Left") else "right"


PAGE_ERRORS = (
    ValueError,
    pdfium.PdfiumError,
    KeyError,
    TypeError,
    OverflowError,
    IndexError,
)


def captioned(page, groups, words):
    """Pictures with words printed beside them are a catalog, not a comic."""
    left, _, _, height = page.get_bbox()
    art = [
        obj.get_bounds()
        for kind, members, _ in groups
        if kind != "text"
        for obj in members
        if obj.type != pdfium.raw.FPDF_PAGEOBJ_TEXT
    ]
    lines = [
        (float(run.x.split()[0]), float(run.y), run.text)
        for _, _, runs in groups
        for run in runs
        if isinstance(run, Run)
    ] + [(x, top + size / 2, text) for text, x, top, size in words]
    beside = sum(
        len(text.split())
        for x, y, text in lines
        if not any(a <= x + left <= c and b <= height - y <= d for a, b, c, d in art)
    )
    # A chapter title, a page number or a credit may stand beside the panels.
    return beside >= 12


def double_pages(document):
    """Wide pages made of two facing pages that can part without cutting a line."""
    sizes, wide = [], {}
    for i in range(len(document)):
        try:
            with closing(document[i]) as page:
                w, h = page.get_size()
                sizes.append((w, h))
                if w >= 1.2 * h:
                    wide[i + 1] = (w, h, sides(page))
        except PAGE_ERRORS:
            continue
    found = [n for n, (_, _, words) in wide.items() if words]
    # A few wide pages among upright ones are foldouts.
    if len(found) < 2 or len(wide) * 2 < len(document):
        return []
    # A cover half as wide shows that the pages are double. Without one, words
    # must stand on both sides, or this may be a landscape book.
    half = any(
        abs(w * 2 - width) < 0.03 * width and abs(h - height) < 0.03 * height
        for w, h in sizes
        for width, height in {value[:2] for value in wide.values()}
    )
    if half:
        proven = len(found) * 2 > len(wide)
    else:
        both = [n for n in found if all(wide[n][2])]
        proven = len(found) == len(wide) and len(both) * 2 >= len(wide)
    # Kobo on iOS shows the first page alone, so splitting it shifts every pair.
    return [n for n in found if n > 1] if proven else []


def analyze_fixed(pdf):
    """Keep only page numbers and layout signals in the saved analysis."""
    direction, first = binding(pdf.reader)
    layers, panels, complex_pages = [], [], []
    faces = Faces()
    try:
        document = pdfium.PdfDocument(pdf.raw)
    except pdfium.PdfiumError:
        # Optional object inspection must not block the original PDF routes.
        return {"engine": "image", "reason": "inspection_unavailable"}
    with document:
        for i in range(len(pdf)):
            n = i + 1
            try:
                with closing(document[i]) as page:
                    groups, painted, words = inspect_groups(
                        page, pdf.reader.pages[i], faces
                    )
                    runs = [run for _, _, group in groups for run in group]
                    # Text baked into a picture or an invisible OCR layer does
                    # not justify rebuilding a scan as live type.
                    if runs or len(groups) > 1 and not painted:
                        layers.append(n)
                    elif painted:
                        complex_pages.append(n)
                    text = " ".join(
                        [run.text for run in runs if isinstance(run, Run)]
                        + [line[0] for line in words]
                    )
                    if (
                        not any(kind != "text" for kind, _, _ in groups)
                        or len(text.split()) >= FEW
                        or is_recipe(text)
                    ):
                        continue
                    # Probe gutters at bounded resolution, including on a
                    # single flattened comic image. Recheck at export scale.
                    scale = min(1, 720 / max(1, *page.get_size()))
                    found = comic.detect(raster(page, scale))
                    if found and not captioned(page, groups, words):
                        panels.append(n)
            except PAGE_ERRORS:
                if n not in layers and n not in complex_pages:
                    complex_pages.append(n)
        spreads = double_pages(document)
    return {
        "engine": "advanced" if layers or panels or direction or spreads else "image",
        "layerPages": layers,
        "panelPages": panels,
        "complexPages": complex_pages,
        "direction": direction,
        "firstPageSide": first,
        "spreadPages": spreads,
    }


def halves(layer, left, right):
    """Whether any of a layer shows between two edges of the page."""
    if isinstance(layer, Art):
        return layer.x < right and layer.x + layer.image.width > left
    if isinstance(layer, Run):
        xs = [float(x) for x in layer.x.split()]
    else:
        xs = [x * float(layer.width) for _, x in layer.glyphs]
    return min(xs) < right and max(xs) >= left


def encode(image, quality):
    if quality and ("A" not in image.getbands() or image.getextrema()[-1][0] == 255):
        buffer = BytesIO()
        image.convert("RGB").save(buffer, "JPEG", quality=quality)
        jpg = buffer.getvalue()
        data = png(image)
        if len(jpg) < len(data):
            return jpg, "jpg"
        return data, "png"
    return png(image), "png"


def isolate(pdf, document, index, faces, scale, layered):
    """The original page is always available, even if object isolation fails."""
    w, h = pdf.get_page_size(index)
    if w * h * scale**2 > 12_000_000:
        image = render(pdf, index, scale)
        return image, [Art(image, 0, 0)], 0, (), "page size"
    with closing(document[index]) as source:
        if abs(source.get_width() - w) > 0.1 or abs(source.get_height() - h) > 0.1:
            image = render(pdf, index, scale)
            return image, [Art(image, 0, 0)], 0, (), "page geometry"
        image = raster(source, scale)
        if not layered:
            return image, [Art(image, 0, 0)], 0, (), None
        try:
            layers, painted, words = separate(
                source, pdf.reader.pages[index], faces, scale, image
            )
        except PAGE_ERRORS:
            return image, [Art(image, 0, 0)], 0, (), "complex artwork or text"
        return image, layers, painted, words, None


def draw(scene, layers):
    """Write live text, letter shapes and pictures in their painted order."""
    letters = {}
    for layer, _ in layers:
        for d, _ in layer.glyphs if isinstance(layer, Shapes) else ():
            letters.setdefault(d, f"g{len(letters)}")
    if letters:
        defs = ET.SubElement(scene, f"{{{SVG}}}defs")
        for d, name in letters.items():
            ET.SubElement(defs, f"{{{SVG}}}path", id=name, d=d)
    for layer, source in layers:
        if isinstance(layer, Run):
            ET.SubElement(
                scene,
                f"{{{SVG}}}text",
                x=layer.x,
                y=layer.y,
                fill=layer.color,
                style=f"font-family:{layer.family};font-size:{layer.size}px;{layer.style}",
            ).text = layer.text
        elif isinstance(layer, Shapes):
            line = ET.SubElement(
                scene,
                f"{{{SVG}}}g",
                fill=layer.color,
                transform=f"translate(0 {layer.y}) scale({layer.width} -{layer.height})",
            )
            for d, x in layer.glyphs:
                ET.SubElement(
                    line,
                    f"{{{SVG}}}use",
                    attrib={f"{{{XLINK}}}href": "#" + letters[d]},
                    x=str(x),
                )
        else:
            ET.SubElement(
                scene,
                f"{{{SVG}}}image",
                attrib={f"{{{XLINK}}}href": source},
                x=str(layer.x),
                y=str(layer.y),
                width=str(layer.image.width),
                height=str(layer.image.height),
            )


def build(pdf, meta, dest, dpi, quality, plan, deadline=None):
    """Pages reached after the deadline become compact page images."""
    if dpi not in (96, 108, 144):
        raise ValueError("Unsupported fixed PDF resolution")
    package, spine, item = package_parts(meta)
    md = package.find("metadata")
    direction, first = plan["direction"], plan["firstPageSide"]
    layer_pages = set(plan["layerPages"])
    panel_pages = set(plan["panelPages"])
    complex_pages = set(plan["complexPages"])
    split_pages = set(plan.get("spreadPages") or ())
    if split_pages:
        direction = direction or "ltr"
    ET.SubElement(md, "meta", property="rendition:layout").text = "pre-paginated"
    ET.SubElement(md, "meta", property="rendition:spread").text = (
        "auto" if first or split_pages else "none"
    )
    if direction:
        spine.set("page-progression-direction", direction)
    nav, contents = navigation(pdf, meta)
    faces = Faces()
    used = set()
    css = [CSS]
    hashes = {}
    stats = {
        "spread": direction if first or split_pages else "single",
        "firstPageSide": first,
        "liveTextPages": 0,
        "outlinedTextPages": [],
        "layerPages": [],
        "textPages": 0,
        "illustrationLayers": 0,
        "splitPages": [],
        "panels": [],
        "fallbackPages": [],
        "paintedTextPages": [],
        "imageOnlyPages": [],
        "standardFontPages": [],
    }
    size = unpacked = 0
    with (
        ZipFile(dest, "x", compression=ZIP_DEFLATED) as z,
        pdfium.PdfDocument(pdf.raw) as document_pdf,
    ):
        write_container(z)
        late = False

        def write(name, data):
            nonlocal size, unpacked
            z.writestr("EPUB/" + name, data)
            # Text and letter shapes shrink to a fraction inside the package.
            size += z.getinfo("EPUB/" + name).compress_size
            unpacked += len(data)
            if size > LIMIT or unpacked > UNPACKED or len(z.filelist) > 2000:
                raise Refusal(
                    "fixed_too_large", "Layered EPUB exceeds the package budget."
                )
            hashes["EPUB/" + name] = sha256(data).digest()

        def picture(key, image, cover=False):
            raw, kind = encode(image, 78 if late else quality)
            name = f"images/{key}.{kind}"
            asset = item(key, name, "image/png" if kind == "png" else "image/jpeg")
            if cover:
                asset.set("properties", "cover-image")
            write(name, raw)
            return name

        for i in range(len(pdf)):
            n = i + 1
            key = f"page-{n}"
            # Stop early once the remaining pages clearly cannot fit.
            if i >= 5 and not late and size / i * len(pdf) > 1.5 * LIMIT:
                raise Refusal(
                    "fixed_too_large", "Layered EPUB exceeds the package budget."
                )
            late = late or deadline is not None and monotonic() > deadline
            scale = (min(dpi, 96) if late else dpi) / 72
            try:
                reference, layers, painted, words, reason = isolate(
                    pdf, document_pdf, i, faces, scale, n in layer_pages and not late
                )
            except (pdfium.PdfiumError, IndexError):
                reference = render(pdf, i, scale)
                layers, painted, words = [Art(reference, 0, 0)], 0, ()
                reason = "page rendering"
            if late and n in layer_pages:
                reason = reason or "time limit"
            if n in complex_pages:
                reason = reason or "complex artwork or text"
            w, h = reference.size
            if reason:
                stats["fallbackPages"].append({"page": n, "reason": reason})
            if painted:
                stats["paintedTextPages"].append(n)
            live = [v for v in layers if isinstance(v, Run)]
            outlined = any(isinstance(v, Shapes) for v in layers)
            if outlined:
                stats["outlinedTextPages"].append(n)
            if live or outlined or len(layers) > 1:
                stats["layerPages"].append(n)
            if live:
                stats["liveTextPages"] += 1
            if any(run.family not in faces.files for run in live):
                stats["standardFontPages"].append(n)
            # Words in artwork or outlines stay searchable. Live text needs no copy.
            hidden = words if live or outlined else printed_lines(pdf, i, scale)
            if not live and not hidden:
                stats["imageOnlyPages"].append(n)
            stats["textPages"] += bool(live or hidden)
            flat = (
                len(layers) == 1
                and isinstance(layers[0], Art)
                and layers[0].image is reference
            )
            if not i and not flat:
                picture("cover", reference, True)
            names = {
                j: picture(f"art-{n}-{j}", layer.image, not i and flat)
                for j, layer in enumerate(layers)
                if isinstance(layer, Art)
            }
            stats["illustrationLayers"] += len(names)
            boxes = (
                comic.detect(reference, direction == "rtl") if n in panel_pages else []
            )
            if boxes:
                stats["panels"].append({"page": n, "boxes": boxes})
            parts = [(key, 0, w)]
            # Panel links already enlarge a wide comic page.
            if n in split_pages and not boxes:
                stats["splitPages"].append(n)
                # Both halves show the same pictures through a shifted window.
                parts = [(0, w // 2), (w // 2, w)]
                if direction == "rtl":
                    parts.reverse()
                parts = [(key, *parts[0]), (key + "-2", *parts[1])]
            for name, left, right in parts:
                doc, body = page(f"Page {n}", meta.language)
                body.set("id", "full")
                body.set("style", f"width:{right - left}px;height:{h}px")
                ET.SubElement(
                    doc.find(NS + "head"),
                    NS + "meta",
                    name="viewport",
                    content=f"width={right - left}, height={h}",
                )
                if boxes:
                    css.append(comic.controls(body, key, boxes, w, h))
                lines = [
                    line
                    for line in hidden
                    if len(parts) == 1 or (line[1] < w // 2) == (left == 0)
                ]
                if lines:
                    behind = ET.SubElement(
                        body, NS + "div", attrib={"class": "page-text"}
                    )
                    for value, x, top, size_px in lines:
                        ET.SubElement(
                            behind,
                            NS + "p",
                            style=f"left:{x - left}px;top:{top}px;font-size:{size_px}px",
                        ).text = value
                scene = ET.SubElement(
                    body,
                    f"{{{SVG}}}svg",
                    nsmap={None: SVG, "xlink": XLINK},
                    width=str(right - left),
                    height=str(h),
                    viewBox=f"{left} 0 {right - left} {h}",
                )
                ET.SubElement(scene, f"{{{SVG}}}title").text = f"Page {n}"
                draw(
                    scene,
                    [
                        (layer, names.get(j))
                        for j, layer in enumerate(layers)
                        if len(parts) == 1 or halves(layer, left, right)
                    ],
                )
                item(name, name + ".xhtml").set("properties", "svg")
                ref = ET.SubElement(spine, "itemref", idref=name)
                if len(parts) == 2:
                    side = "right" if left else "left"
                    ref.set("properties", f"page-spread-{side}")
                elif split_pages:
                    ref.set("properties", "rendition:page-spread-center")
                elif first:
                    side = (
                        first if not i % 2 else ("right" if first == "left" else "left")
                    )
                    ref.set("properties", f"page-spread-{side}")
                write(name + ".xhtml", document(doc))
            used.update(run.family for run in live if run.family in faces.files)
        for family in sorted(used):
            data, ext = faces.files[family]
            name = f"fonts/{family}.{ext}"
            item(family, name, "font/" + ext)
            write(name, data)
            css.append(f'@font-face {{font-family:{family};src:url("{name}");}}')
        if not first and not stats["splitPages"]:
            stats["spread"] = "single"
        stats["embeddedFonts"] = len(used)
        stats["panelCount"] = sum(len(entry["boxes"]) for entry in stats["panels"])
        accessibility(
            md,
            modes=["visual"] + (["textual"] if stats["textPages"] else []),
            sufficient="visual",
            features=["tableOfContents"] if contents else ["none"],
            hazard="none",
            summary="Fixed pages preserve the printed design. Some text may be part of the artwork. Zoom to enlarge the page.",
        )
        write("style.css", "\n".join(css).encode())
        write("nav.xhtml", document(nav))
        write("content.opf", document(package, ""))
    return stats, hashes


def verify(path, hashes):
    with ZipFile(path) as z:
        if set(z.namelist()) != {"mimetype", "META-INF/container.xml", *hashes}:
            raise ValueError("Changed layered publication inventory")
        for name, expected in hashes.items():
            if sha256(z.read(name)).digest() != expected:
                raise ValueError("Changed fixed-layout layer, position or navigation")


def publish(pdf, meta, source_id, dest, output, steps, plan, **options):
    """Return None before validation if a plain image edition is needed."""
    # Checks and plain pages take longer in a long book, so layers get less.
    allowance = LAYER_SECONDS - max(0, len(pdf) - 600) / 2
    deadline = monotonic() + max(20, allowance)
    for dpi, quality in steps:
        try:
            stats, hashes = build(pdf, meta, dest, dpi, quality, plan, deadline)
            break
        except Refusal as exc:
            if exc.code != "fixed_too_large":
                raise
            dest.unlink()
            if (dpi, quality) == steps[-1]:
                return None
    if not (
        stats["layerPages"]
        or stats["panelCount"]
        or stats["splitPages"]
        or plan["direction"]
    ):
        # Nothing survived isolation or the full-resolution gutter check.
        dest.unlink()
        return None
    result = qualify(dest, output, verify=lambda path: verify(path, hashes), **options)
    result["gates"].update(
        content="Layer and asset hashes checked",
        formatting="Fixed page order, positions and navigation retained",
    )
    warnings = [
        "Fixed pages zoom as a unit. Check text, page pairs and panel links in your reading app."
    ]
    if stats["paintedTextPages"] or stats["fallbackPages"]:
        warnings.append(
            "Some text or pages stayed as artwork. See the fixed layout report for page numbers."
        )
    if stats["standardFontPages"]:
        warnings.append(
            "Standard PDF fonts without embedded data use reader equivalents."
        )
    if (dpi, quality) != steps[0]:
        warnings.append("Artwork was compressed to fit the EPUB size limit.")
    return {
        **result,
        "sourceFormat": "pdf",
        "sourceId": source_id,
        "layout": "fixed",
        "pdfEngine": "pdfium",
        "pages": len(pdf),
        "textPages": stats.pop("textPages"),
        "advancedLayout": stats,
        "dpi": dpi,
        "imageQuality": quality,
        "ocrPages": [],
        "warnings": warnings,
    }
