"""Resolve paragraph semantics without replacing the original Word style name."""

import re

WORD_ROLES = {
    "title": "book-title",
    "book title": "book-title",
    "subtitle": "subtitle",
    "tagline": "tagline",
    "sub intro": "tagline",
    "author": "author-name",
    "author name": "author-name",
    "author-name": "author-name",
    "byline": "author-name",
    "publisher": "publisher",
    "copyright": "copyright",
    "dedication": "dedication",
    "epigraph": "epigraph",
    "part title": "part-title",
    "chapter number": "chapter-number",
    "chapter title": "chapter-title",
    "chapter subtitle": "chapter-subtitle",
    "section title": "section-title",
}
SPECIAL = {
    "half title": "half-title",
    "half-title": "half-title",
    "isbn": "isbn",
    "part number": "part-number",
    "section heading": "section-title",
    "subheading": "subheading",
    "opening paragraph": "opening-paragraph",
    "dialogue": "dialogue",
    "list paragraph": "list",
    "block quotation": "quote",
    "image caption": "caption",
    "scene break": "scene-break",
    "toc heading": "contents-title",
    "footnote text": "footnotes",
    "endnote text": "endnotes",
}
KINDS = {
    "quote": "quote",
    "intense quote": "quote",
    "verse": "verse",
    "poetry": "verse",
    "caption": "caption",
}
PROTECTED = {*WORD_ROLES, *SPECIAL, *KINDS}
PARAGRAPH_NAMES = {*PROTECTED, "no spacing", "body text"}
REFERENCES = {"book title", "subtle reference", "intense reference"}
REFERENCE_IDS = {name.replace(" ", ""): name for name in REFERENCES}
BUILTIN_IDS = {name.replace(" ", ""): name for name in PARAGRAPH_NAMES}
HEADING = re.compile(r"heading\s*([1-9])")
LIST_STYLE = re.compile(r"list (bullet|number)(?: ([2-5]))?")


def reference_only(styles, runs):
    """A cited work may be bold or in small caps without being a heading."""
    visible = [r for r in runs if r.text and r.text.strip()]
    return bool(visible) and all(
        r.style and styles[r.style].word_name in REFERENCES for r in visible
    )


def reference_name(chain):
    """Recognize derived references and built-ins with translated display names."""
    for style in chain:
        name = (style.name or "").strip().casefold()
        if name in REFERENCES:
            return name
        if style.builtin and style.style_id.casefold() in REFERENCE_IDS:
            return REFERENCE_IDS[style.style_id.casefold()]
    return None


def resolved_name(p, chain):
    """Keep sourceName for display and resolve Word semantics independently."""
    outline = next(
        (
            level
            for node in [p._p, *(s.element for s in chain)]
            for level in node.xpath("./w:pPr/w:outlineLvl/@w:val")
            if re.fullmatch("[0-9]", level)
        ),
        None,
    )
    if outline is not None and outline != "9":
        return f"heading {min(6, int(outline) + 1)}"
    for style in chain:
        name = (style.name or "").strip().casefold()
        ident = style.style_id.casefold() if style.builtin else ""
        custom = {
            "chapterheading": "chapter title",
            "chtitle": "chapter title",
            "bookchapter": "chapter title",
            "chapternumber": "chapter number",
            "chaptername": "chapter title",
            "chaptertitle": "chapter title",
            "scenedivider": "scene break",
            "pullquote": "quote",
            "bodyfirst": "opening paragraph",
            "bodycopy": "body text",
            "sectionheading": "section heading",
        }
        alias = custom.get(re.sub(r"[ _-]", "", name))
        if alias:
            return alias
        if (
            name in PARAGRAPH_NAMES
            or LIST_STYLE.fullmatch(name)
            or re.fullmatch(r"toc\s*\d+", name)
        ):
            return name
        if ident in BUILTIN_IDS:
            return BUILTIN_IDS[ident]
        match = HEADING.fullmatch(name) or HEADING.fullmatch(ident)
        if match:
            return "body text" if outline == "9" else f"heading {min(6, int(match[1]))}"
    return None
