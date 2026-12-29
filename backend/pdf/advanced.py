"""Layered fixed-layout EPUB 3 for illustrated PDF books."""

from contextlib import closing
from hashlib import sha256
from io import BytesIO
from zipfile import ZIP_DEFLATED, ZipFile

import pypdfium2 as pdfium
from lxml import etree as ET

from ..epub import NS, accessibility, document, package_parts, page, write_container
from ..layouts import FEW, is_recipe
from ..quality import qualify
from ..reasons import Refusal
from . import panels as comic
from .fixed import LIMIT, navigation, printed_lines
from .layers import Art, Faces, Run, inspect_groups, raster, separate
from .source import png, render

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
                    groups, painted = inspect_groups(page, pdf.reader.pages[i], faces)
                    runs = [run for _, _, group in groups for run in group]
                    # Text baked into a picture or an invisible OCR layer does
                    # not justify rebuilding a scan as live type.
                    if runs or len(groups) > 1 and not painted:
                        layers.append(n)
                    elif painted:
                        complex_pages.append(n)
                    text = " ".join(run.text for run in runs)
                    if (
                        not any(kind != "text" for kind, _, _ in groups)
                        or len(text.split()) >= FEW
                        or is_recipe(text)
                    ):
                        continue
                    # Probe gutters at bounded resolution, including on a
                    # single flattened comic image. Recheck at export scale.
                    scale = min(1, 720 / max(1, *page.get_size()))
                    if comic.detect(raster(page, scale)):
                        panels.append(n)
            except PAGE_ERRORS:
                if n not in layers and n not in complex_pages:
                    complex_pages.append(n)
    return {
        "engine": "advanced" if layers or panels or direction else "image",
        "layerPages": layers,
        "panelPages": panels,
        "complexPages": complex_pages,
        "direction": direction,
        "firstPageSide": first,
    }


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
        return image, [Art(image, 0, 0)], 0, "page size"
    with closing(document[index]) as source:
        if abs(source.get_width() - w) > 0.1 or abs(source.get_height() - h) > 0.1:
            image = render(pdf, index, scale)
            return image, [Art(image, 0, 0)], 0, "page geometry"
        image = raster(source, scale)
        if not layered:
            return image, [Art(image, 0, 0)], 0, None
        try:
            layers, painted = separate(
                source, pdf.reader.pages[index], faces, scale, image
            )
        except PAGE_ERRORS:
            return image, [Art(image, 0, 0)], 0, "complex artwork or text"
        return image, layers, painted, None


def build(pdf, meta, dest, dpi, quality, plan, previews):
    if dpi not in (96, 108, 144):
        raise ValueError("Unsupported fixed PDF resolution")
    package, spine, item = package_parts(meta)
    md = package.find("metadata")
    direction, first = plan["direction"], plan["firstPageSide"]
    layer_pages = set(plan["layerPages"])
    panel_pages = set(plan["panelPages"])
    complex_pages = set(plan["complexPages"])
    ET.SubElement(md, "meta", property="rendition:layout").text = "pre-paginated"
    ET.SubElement(md, "meta", property="rendition:spread").text = (
        "landscape" if first else "none"
    )
    if direction:
        spine.set("page-progression-direction", direction)
    nav, contents = navigation(pdf, meta)
    faces = Faces()
    used = set()
    css = [CSS]
    hashes = {}
    stats = {
        "spread": direction if first else "single",
        "firstPageSide": first,
        "liveTextPages": 0,
        "layerPages": [],
        "textPages": 0,
        "illustrationLayers": 0,
        "panels": [],
        "fallbackPages": [],
        "paintedTextPages": [],
        "imageOnlyPages": [],
        "standardFontPages": [],
    }
    size = 0
    with (
        ZipFile(dest, "x", compression=ZIP_DEFLATED) as z,
        pdfium.PdfDocument(pdf.raw) as document_pdf,
    ):
        write_container(z)

        def write(name, data):
            nonlocal size
            size += len(data)
            if size > LIMIT or len(z.filelist) >= 2000:
                raise Refusal(
                    "fixed_too_large", "Layered EPUB exceeds the package budget."
                )
            hashes["EPUB/" + name] = sha256(data).digest()
            z.writestr("EPUB/" + name, data)

        def picture(key, image, cover=False):
            raw, kind = encode(image, quality)
            name = f"images/{key}.{kind}"
            asset = item(key, name, "image/png" if kind == "png" else "image/jpeg")
            if cover:
                asset.set("properties", "cover-image")
            write(name, raw)
            return name

        for i in range(len(pdf)):
            n = i + 1
            key = f"page-{n}"
            try:
                reference, layers, painted, reason = isolate(
                    pdf, document_pdf, i, faces, dpi / 72, n in layer_pages
                )
            except (pdfium.PdfiumError, IndexError):
                reference = render(pdf, i, dpi / 72)
                layers, painted, reason = [Art(reference, 0, 0)], 0, "page rendering"
            if n in complex_pages:
                reason = reason or "complex artwork or text"
            w, h = reference.size
            if previews is not None:
                thumb = reference.copy()
                # Bound the accumulated preview even for long text-only books.
                edge = min(1600, int((64_000_000 / len(pdf)) ** 0.5))
                thumb.thumbnail((edge, edge))
                previews.append(encode(thumb, 88))
            if reason:
                stats["fallbackPages"].append({"page": n, "reason": reason})
            if painted:
                stats["paintedTextPages"].append(n)
            live = [v for v in layers if isinstance(v, Run)]
            if live or len(layers) > 1:
                stats["layerPages"].append(n)
            if live:
                stats["liveTextPages"] += 1
            if any(run.family not in faces.files for run in live):
                stats["standardFontPages"].append(n)
            doc, body = page(f"Page {n}", meta.language)
            body.set("id", "full")
            body.set("style", f"width:{w}px;height:{h}px")
            ET.SubElement(
                doc.find(NS + "head"),
                NS + "meta",
                name="viewport",
                content=f"width={w}, height={h}",
            )
            boxes = (
                comic.detect(reference, direction == "rtl") if n in panel_pages else []
            )
            if boxes:
                stats["panels"].append({"page": n, "boxes": boxes})
                css.append(comic.controls(body, key, boxes, w, h))
            # All-raster pages retain the original search layer where available.
            hidden = () if live else printed_lines(pdf, i, dpi / 72)
            if not live and not hidden:
                stats["imageOnlyPages"].append(n)
            if hidden:
                behind = ET.SubElement(body, NS + "div", attrib={"class": "page-text"})
                for value, left, top, size_px in hidden:
                    ET.SubElement(
                        behind,
                        NS + "p",
                        style=f"left:{left}px;top:{top}px;font-size:{size_px}px",
                    ).text = value
            stats["textPages"] += bool(live or hidden)
            scene = ET.SubElement(
                body,
                f"{{{SVG}}}svg",
                nsmap={None: SVG, "xlink": XLINK},
                width=str(w),
                height=str(h),
                viewBox=f"0 0 {w} {h}",
            )
            ET.SubElement(scene, f"{{{SVG}}}title").text = f"Page {n}"
            flat = (
                len(layers) == 1
                and isinstance(layers[0], Art)
                and layers[0].image is reference
            )
            if not i and not flat:
                picture("cover", reference, True)
            for j, layer in enumerate(layers):
                if isinstance(layer, Run):
                    if layer.family in faces.files:
                        used.add(layer.family)
                    ET.SubElement(
                        scene,
                        f"{{{SVG}}}text",
                        x=layer.x,
                        y=layer.y,
                        fill=layer.color,
                        style=f"font-family:{layer.family};font-size:{layer.size}px;{layer.style}",
                    ).text = layer.text
                else:
                    name = picture(f"art-{n}-{j}", layer.image, not i and flat)
                    ET.SubElement(
                        scene,
                        f"{{{SVG}}}image",
                        attrib={f"{{{XLINK}}}href": name},
                        x=str(layer.x),
                        y=str(layer.y),
                        width=str(layer.image.width),
                        height=str(layer.image.height),
                    )
                    stats["illustrationLayers"] += 1
            item(key, key + ".xhtml").set("properties", "svg")
            ref = ET.SubElement(spine, "itemref", idref=key)
            if first:
                side = first if not i % 2 else ("right" if first == "left" else "left")
                ref.set("properties", f"page-spread-{side}")
            write(key + ".xhtml", document(doc))
        for family in sorted(used):
            data, ext = faces.files[family]
            name = f"fonts/{family}.{ext}"
            item(family, name, "font/" + ext)
            write(name, data)
            css.append(f'@font-face {{font-family:{family};src:url("{name}");}}')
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


def publish(pdf, meta, source_id, dest, output, steps, plan, previews, **options):
    """Return None before validation if a plain image edition is needed."""
    for dpi, quality in steps:
        if previews is not None:
            previews.clear()
        try:
            stats, hashes = build(pdf, meta, dest, dpi, quality, plan, previews)
            break
        except Refusal as exc:
            if exc.code != "fixed_too_large":
                raise
            dest.unlink()
            if (dpi, quality) == steps[-1]:
                return None
    if not (stats["layerPages"] or stats["panelCount"] or plan["direction"]):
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
