"""Pre-paginated EPUB 3 with automatic selection of live layers or images."""

import re
from dataclasses import dataclass
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

from lxml import etree as ET
from pypdf.errors import PyPdfError

from ..epub import (
    EP,
    NS,
    accessibility,
    document,
    package_parts,
    page,
    write_container,
)
from ..quality import qualify
from ..reasons import Refusal
from ..scratch import scratch
from .layout import lines, native
from .source import open_pdf, png, render


@dataclass(frozen=True)
class Frame:
    key: str
    width: int
    height: int
    digest: str
    kind: str = "png"
    # The printed lines behind the picture, in reading position.
    text: tuple = ()


LIMIT = 48_000_000
# Resolution and JPEG quality, best first. None keeps the pages lossless.
STEPS = ((144, None), (144, 88), (108, 85), (96, 78))


# The picture covers the words, so a reader that ignores colors shows no double
# text. Search and speech still find them.
STYLE = """html,
body {
  margin: 0;
  padding: 0;
}

.page-text p {
  position: absolute;
  margin: 0;
  line-height: 1;
  white-space: pre;
  color: transparent;
}

img {
  position: absolute;
  top: 0;
  left: 0;
  z-index: 1;
}
"""


def printed_lines(pdf, index, scale):
    """The page's own text with positions in picture pixels, or nothing."""
    _, height = pdf.get_page_size(index)
    try:
        words = native(pdf.page(index).get_page(), {}, height, index + 1)
    except Refusal:
        # Turned or unmapped letters would only add noise.
        return ()
    result = []
    for line in lines(words, index + 1) if words else ():
        text = re.sub(r"[^\t\n\r\x20-\ud7ff\ue000-\ufffd]", "", line.text)
        if text.strip():
            box = line.left, line.top, line.bottom - line.top
            result.append((text, *(round(v * scale) for v in box)))
    return tuple(result)


def bookmark_tree(pdf):
    """Only use bounded outlines with verified destinations in reading order."""
    found = []

    def walk(entries, depth):
        if depth > 12 or len(entries) > 10000:
            raise ValueError("Oversized PDF outline")
        valid = False
        for entry in entries:
            if isinstance(entry, list):
                if valid:
                    walk(entry, depth + 1)
                continue
            valid = False
            page = pdf.reader.get_destination_page_number(entry)
            title = " ".join(str(entry.title or "").split())[:200]
            if title and page is not None and 0 <= page < len(pdf):
                found.append((title, page, depth))
                valid = True
                if len(found) > 10000:
                    raise ValueError("Oversized PDF outline")

    try:
        walk(pdf.reader.outline, 0)
    except (
        PyPdfError,
        ValueError,
        KeyError,
        AttributeError,
        TypeError,
        RecursionError,
    ):
        return []
    pages = [p for _, p, _ in found]
    return found if len(found) > 1 and pages == sorted(pages) else []


def bookmarks(pdf):
    return [(title, page) for title, page, depth in bookmark_tree(pdf) if depth == 0]


def verify_fixed(path, frames, contents=()):
    with ZipFile(path) as z:
        opf = ET.fromstring(z.read("EPUB/content.opf"))
        if opf.findtext('.//{*}meta[@property="rendition:layout"]') != "pre-paginated":
            raise ValueError("Missing fixed layout declaration")
        if [e.get("idref") for e in opf.findall(".//{*}itemref")] != [
            f.key for f in frames
        ]:
            raise ValueError("Fixed page order mismatch")
        nav = ET.fromstring(z.read("EPUB/nav.xhtml"))
        pages = [f.key + ".xhtml" for f in frames]
        lists = [
            [(e.text, e.get("href")) for e in part.iter(NS + "a")]
            for part in nav.iter(NS + "nav")
        ]
        expected = [(f"Page {i}", href) for i, href in enumerate(pages, 1)]
        if lists != (
            [[(title, pages[i]) for title, i in contents], expected]
            if contents
            else [expected]
        ):
            raise ValueError("Fixed navigation mismatch")
        for frame in frames:
            doc = ET.fromstring(z.read(f"EPUB/{frame.key}.xhtml"))
            viewport = doc.find('.//{*}meta[@name="viewport"]')
            img = doc.find(".//{*}img")
            if (
                viewport is None
                or viewport.get("content")
                != f"width={frame.width}, height={frame.height}"
                or img is None
                or img.get("src") != f"images/{frame.key}.{frame.kind}"
                or img.get("width") != str(frame.width)
                or img.get("height") != str(frame.height)
            ):
                raise ValueError("Page geometry mismatch")
            if [p.text for p in doc.iter(NS + "p")] != [t[0] for t in frame.text]:
                raise ValueError("Page text mismatch")
            if sha256(z.read("EPUB/" + img.get("src"))).hexdigest() != frame.digest:
                raise ValueError("Page raster mismatch")


def navigation(pdf, meta):
    nav, body = page(meta.title, meta.language)

    def listing(kind):
        part = ET.SubElement(body, NS + "nav", attrib={f"{{{EP}}}type": kind})
        return ET.SubElement(part, NS + "ol")

    def entry(parent, label, index):
        ET.SubElement(
            ET.SubElement(parent, NS + "li"), NS + "a", href=f"page-{index + 1}.xhtml"
        ).text = label

    contents = bookmark_tree(pdf)
    if contents:
        levels = [listing("toc")]
        for title, index, depth in contents:
            levels = levels[: depth + 1]
            if depth == len(levels):
                levels.append(ET.SubElement(levels[-1][-1], NS + "ol"))
            entry(levels[-1], title, index)
    ol = listing("page-list" if contents else "toc")
    for i in range(len(pdf)):
        entry(ol, f"Page {i + 1}", i)
    return nav, contents


def build_fixed(pdf, meta, dest, *, dpi=144, quality=None):
    if dpi not in (96, 108, 144):
        raise ValueError("Unsupported fixed PDF resolution")
    package, spine, item = package_parts(meta)
    md = package.find("metadata")
    ET.SubElement(md, "meta", property="rendition:layout").text = "pre-paginated"
    ET.SubElement(md, "meta", property="rendition:spread").text = "none"
    nav, contents = navigation(pdf, meta)
    frames = []
    total = 0
    with ZipFile(dest, "x", compression=ZIP_DEFLATED) as z:
        write_container(z)
        z.writestr(
            "EPUB/style.css",
            STYLE,
        )
        for i in range(len(pdf)):
            key = f"page-{i + 1}"
            image = render(pdf, i, dpi / 72)
            data, kind = png(image), "png"
            if quality:
                compact = BytesIO()
                image.convert("RGB").save(compact, "JPEG", quality=quality)
                if len(compact.getvalue()) < len(data):
                    data, kind = compact.getvalue(), "jpg"
            w, h = image.size
            total += len(data)
            # Stop early once the remaining pages clearly cannot fit.
            if total > LIMIT or i >= 4 and total / (i + 1) * len(pdf) > 1.5 * LIMIT:
                raise Refusal(
                    "fixed_too_large",
                    "Fixed-layout images exceed the EPUB size budget. Try a lower --fixed-dpi.",
                )
            text = printed_lines(pdf, i, dpi / 72)
            frames.append(Frame(key, w, h, sha256(data).hexdigest(), kind, text))
            label = f"Page {i + 1}"
            doc, body = page(label, meta.language)
            ET.SubElement(
                doc.find(NS + "head"),
                NS + "meta",
                name="viewport",
                content=f"width={w}, height={h}",
            )
            if text:
                layer = ET.SubElement(body, NS + "div", attrib={"class": "page-text"})
                for value, left, top, size in text:
                    ET.SubElement(
                        layer,
                        NS + "p",
                        style=f"left:{left}px;top:{top}px;font-size:{size}px",
                    ).text = value
            ET.SubElement(
                body,
                NS + "img",
                src=f"images/{key}.{kind}",
                alt=label,
                width=str(w),
                height=str(h),
            )
            item(key, key + ".xhtml")
            picture = item(
                f"image-{i + 1}",
                f"images/{key}.{kind}",
                "image/png" if kind == "png" else "image/jpeg",
            )
            if not i:
                # Stores and libraries show the first page as the cover.
                picture.set("properties", "cover-image")
            ET.SubElement(spine, "itemref", idref=key)
            z.writestr(f"EPUB/images/{key}.{kind}", data)
            z.writestr("EPUB/" + key + ".xhtml", document(doc))
        readable = sum(bool(f.text) for f in frames)
        accessibility(
            md,
            modes=["visual"] + (["textual"] if readable else []),
            sufficient="visual",
            features=(["tableOfContents"] if contents else [])
            + (["pageNavigation"] if readable else [])
            or ["none"],
            hazard="none",
            summary="Every page is a picture of the printed page, so the text cannot be resized."
            + (
                " The printed words are included for search and read-aloud."
                if readable == len(frames)
                else " The printed words are included on some pages only."
                if readable
                else " It cannot be searched or read aloud."
            ),
        )
        z.writestr("EPUB/nav.xhtml", document(nav))
        z.writestr("EPUB/content.opf", document(package, ""))
    return frames


def fixed(
    path,
    output,
    *,
    auto=True,
    stage=None,
    dpi=None,
    expected_source=None,
    plan=None,
    recovery=False,
    page_view="single",
    **kwargs,
):
    """Use the best quality that fits, or exactly the resolution asked for."""
    with (
        open_pdf(path, **kwargs) as (pdf, _, source, meta),
        scratch(Path(output).parent) as folder,
    ):
        if expected_source and source.id != expected_source:
            raise ValueError("Changed source PDF")
        dest = folder / "fixed.epub"
        steps = [(dpi, None)] if dpi else STEPS
        if not recovery and plan is None:
            from .advanced import analyze_fixed

            plan = analyze_fixed(pdf)
        if plan and page_view == "spreads" and plan.get("spreadPages"):
            # Without the split, the engine must have another reason for layers.
            layered = plan["layerPages"] or plan["panelPages"] or plan["direction"]
            plan = {
                **plan,
                "spreadPages": [],
                "engine": "advanced" if layered else "image",
            }
        if not recovery and plan["engine"] == "advanced":
            from .advanced import publish

            report = publish(
                pdf,
                meta,
                source.id,
                dest,
                output,
                steps,
                plan,
                auto=auto,
                stage=stage,
            )
            if report is not None:
                return {**report, "fixedEngine": "advanced"}
        for scale, quality in steps:
            try:
                contents = [(title, page) for title, page, _ in bookmark_tree(pdf)]
                frames = build_fixed(pdf, meta, dest, dpi=scale, quality=quality)
                break
            except Refusal as exc:
                if exc.code != "fixed_too_large" or (scale, quality) == steps[-1]:
                    raise
                dest.unlink()
        readable = sum(bool(f.text) for f in frames)
        warnings = [
            "Each page is a picture, so readers can zoom in but can’t resize the text."
            + (
                ""
                if readable
                else " This PDF has no text of its own, so the words can’t be searched either."
            )
        ]
        if (scale, quality) != steps[0]:
            warnings.append(
                "The page pictures were compressed so that the EPUB stays under 50 MB. Zoom in on the preview to check fine print."
            )
        if plan and plan["engine"] == "advanced":
            warnings.append(
                "The layered edition could not preserve usable layers within the file limits. This EPUB keeps the original page images."
            )
        result = qualify(
            dest,
            output,
            auto=auto,
            stage=stage,
            verify=lambda p: verify_fixed(p, frames, contents),
        )
        result["gates"].update(
            content="Page raster hashes and sequence compared",
            formatting="Page dimensions, navigation and viewport checked",
        )
        return {
            **result,
            "sourceFormat": "pdf",
            "sourceId": source.id,
            "layout": "fixed",
            "fixedEngine": "image",
            "pdfEngine": "docling-parse",
            "pages": len(frames),
            "textPages": readable,
            "dpi": scale,
            "ocrPages": [],
            "imageQuality": quality,
            "warnings": warnings,
        }
