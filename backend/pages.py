"""Pages a design can add around the manuscript, and the cover it opens with."""

from datetime import UTC, datetime

from .model import Block, Run, Section

LABELS = {
    "copyright": "Copyright",
    "dedication": "Dedication",
    "preface": "Preface",
    "acknowledgments": "Acknowledgements",
    "about-the-author": "About the Author",
}
FRONT = ("title", "copyright", "dedication", "preface")
BACK = ("acknowledgments", "about-the-author")
CHOICES = FRONT + BACK


def missing_sections(roles, headings):
    """Match the detected role or the heading, including both spellings."""
    return [
        key
        for key in CHOICES[2:]
        if key not in roles
        and key.replace("-", " ") not in headings
        and LABELS[key].casefold() not in headings
    ]


def text_of(block):
    return " ".join("".join(r.text or " " for r in block.runs).split())


def same(a, b):
    return bool(a and b) and " ".join(a.split()).casefold() == (
        " ".join(b.split()).casefold()
    )


def missing(book):
    """The pages a finished book usually has and this one lacks."""
    from .word_structure import LEGAL

    blocks = [b for b in book.blocks() if b.type != "image"]
    ids = {b.id for b in blocks}
    roles = {b.wordRole for b in blocks}
    opening = [text_of(b) for b in blocks[:40]]
    ending = [text_of(b) for b in blocks[-20:]]
    result = []
    if (
        "title-page" not in ids
        and "book-title" not in roles
        and not any(same(t, book.metadata.title) for t in opening)
    ):
        result.append("title")
    if (
        "copyright" not in ids
        and "copyright" not in roles
        and not any(LEGAL.match(t) for t in opening + ending)
    ):
        result.append("copyright")
    # A source can have an ordinary heading without a recognized Word role.
    headings = {text_of(b).casefold() for b in blocks if b.level}
    headings.update(
        text_of(s.blocks[0]).casefold() for s in book.chapters() if s.blocks
    )
    headings.update(n.label.strip().casefold() for n in book.toc)
    return result + missing_sections(roles | ids, headings)


def styled_body(body):
    lines = []
    styled = False
    for block in body:
        lines.append({"kind": "paragraph", "align": None, "runs": []})
        for run in block.runs:
            marks = [
                m for m in ("bold", "italic", "underline", "strike") if m in run.marks
            ]
            styled |= bool(marks)
            for i, text in enumerate((run.text or "\n").split("\n")):
                if i:
                    lines.append({"kind": "paragraph", "align": None, "runs": []})
                if text:
                    lines[-1]["runs"].append(
                        {"text": text, "marks": marks, "href": None}
                    )
    return {"rich": lines} if styled else {}


def page_blocks(value, role, prefix, first_id=None, offset=0):
    """Group adjacent list items and preserve the original page's link target."""
    if isinstance(value, str):
        value = [
            {"runs": [{"text": s.strip()}]} for s in value.splitlines() if s.strip()
        ]
    blocks = []
    for line in value:
        kind = line.get("kind", "paragraph")
        runs = [Run(**run) for run in line["runs"]]
        if kind != "rule" and not any(r.text.strip() for r in runs):
            continue
        index = len(blocks) + offset
        ident = (
            first_id
            if first_id and not blocks
            else (f"{prefix}-{index}" if index else prefix)
        )
        if kind == "rule":
            blocks.append(Block(id=ident, sourceRef="bookhiiv", type="sceneBreak"))
            continue
        item = kind in ("bullet", "ordered")
        if item:
            ordered = kind == "ordered"
            current = blocks[-1] if blocks and blocks[-1].ordered == ordered else None
            list_id = current.id if current else ident
            ident = f"{list_id}-item-{len(current.items) if current else 0}"
        block = Block(
            id=ident,
            sourceRef="bookhiiv",
            type="quote" if kind == "quote" else "paragraph",
            wordRole="quote" if kind == "quote" else role,
            pageAlign=line.get("align"),
            runs=runs,
        )
        if item:
            if current:
                current.items.append([block])
            else:
                blocks.append(
                    Block(
                        id=list_id,
                        sourceRef="bookhiiv",
                        type="list",
                        ordered=ordered,
                        items=[[block]],
                    )
                )
        else:
            blocks.append(block)
    if not any(b.type != "sceneBreak" for b in blocks):
        raise ValueError("Missing page text")
    return blocks


def existing(book):
    """Locate unambiguous text pages. Keep section headings and link targets."""
    from .word_structure import LEGAL

    targets = {r.target for b in book.blocks() for r in b.runs if r.target}
    pending = list(book.toc)
    while pending:
        node = pending.pop()
        targets.add(node.target)
        pending.extend(node.children)
    names = {label.casefold(): key for key, label in LABELS.items()}
    names["acknowledgments"] = "acknowledgments"
    found = {}
    cover = cover_section(book)
    for index, section in enumerate(s for s in book.chapters() if s is not cover):
        blocks = section.blocks
        if not blocks:
            continue
        first = blocks[0]
        heading = names.get(text_of(first).casefold())
        key = heading or first.wordRole or first.id
        if key not in LABELS and LEGAL.match(text_of(first)):
            key = "copyright"
        spans = []
        if key in LABELS:
            spans.append((key, int(bool(heading)), len(blocks)))
        else:
            # Word can put a notice directly after the byline in the same section.
            for i, block in enumerate(blocks):
                if block.wordRole not in ("copyright", "dedication"):
                    continue
                if spans and spans[-1][0] == block.wordRole and spans[-1][2] == i:
                    spans[-1] = (block.wordRole, spans[-1][1], i + 1)
                else:
                    spans.append((block.wordRole, i, i + 1))
        for key, start, stop in spans:
            body = blocks[start:stop]
            if (
                key in found
                or not body
                or any(
                    b.type != "paragraph"
                    or (i and b.id in targets)
                    or b.wordRole
                    in (set(LABELS) - {key})
                    | {"book-title", "author-name", "chapter-title"}
                    or any(r.noteId or r.target or r.href for r in b.runs)
                    for i, b in enumerate(body)
                )
            ):
                found[key] = None
                continue
            text = "\n".join(
                "".join(r.text or "\n" for r in b.runs) for b in body
            ).strip()
            if text:
                found[key] = {
                    "section": index,
                    "start": start,
                    "count": len(body),
                    "text": text,
                    **styled_body(body),
                }
    return {k: v for k, v in found.items() if v}


def offer(info, book):
    original = existing(book)
    info["existingPages"] = original
    info["pages"] = [k for k in CHOICES if k in original or k in info["pages"]]
    info["pageOptionsVersion"] = 4


def replace_pages(book, edits):
    """Change only the approved spans, in reverse order so offsets stay stable."""
    if not edits:
        return book
    book = book.model_copy(deep=True)
    matches = existing(book)
    if not edits.keys() <= matches.keys():
        raise ValueError("The original book page is no longer identifiable")
    cover = cover_section(book)
    sections = [s for s in book.chapters() if s is not cover]
    for key in sorted(edits, key=lambda k: matches[k]["start"], reverse=True):
        span = matches[key]
        if edits[key] == span["text"] or edits[key] == span.get("rich"):
            continue
        blocks = sections[span["section"]].blocks
        start = span["start"]
        role = key if key in ("copyright", "dedication") else "body-paragraph"
        blocks[start : start + span["count"]] = page_blocks(
            edits[key], role, f"edited-{key}", first_id=blocks[start].id
        )
    book.references()
    return book


def legal_lines(meta, year=None):
    """The plain notice most books carry. Only English books get its phrases."""
    year = year or datetime.now(UTC).year
    english = meta.language.split("-")[0].lower() == "en"
    return [
        line
        for line in (
            meta.title,
            f"Copyright © {year} {meta.author}",
            "All rights reserved." if english else None,
            (f"Published by {meta.publisher}" if english else meta.publisher)
            if meta.publisher
            else None,
            f"ISBN {meta.isbn}" if meta.isbn else None,
        )
        if line
    ]


def written(key, lines, body=None):
    ident = "added-" + key
    heading = key not in ("title", "copyright", "dedication")
    if heading:
        lines.insert(0, (key, LABELS[key]))
    return Section(
        id=ident + "-page",
        role="back" if key in BACK else "front",
        sourceRef="bookhiiv",
        blocks=[
            Block(
                id=ident if not n else f"{ident}-{n}",
                sourceRef="bookhiiv",
                type="heading" if heading and not n else "paragraph",
                level=1 if heading and not n else None,
                wordRole=role,
                runs=[Run(text=line)],
            )
            for n, (role, line) in enumerate(lines)
        ]
        + (
            page_blocks(
                body,
                key if key in ("copyright", "dedication") else "body-paragraph",
                ident,
                offset=len(lines),
            )
            if body is not None
            else []
        ),
    )


def cover_section(book):
    """The page that only shows the cover the file came with."""
    first = book.sections[0]
    cover = book.metadata.coverAssetId
    if (
        cover
        and not first.sections
        and first.blocks
        and all(b.assetId == cover for b in first.blocks)
    ):
        return first
    return None


def replace_cover(book, asset, data):
    """Open with the author's picture. A cover page from the file makes way."""
    book = book.model_copy(deep=True)
    book._files = dict(book._files)
    old = cover_section(book)
    if old and len(book.sections) > 1:
        gone = {b.id for b in old.blocks}
        linked = {r.target for b in book.blocks() for r in b.runs}
        toc = [n for n in book.toc if n.target not in gone]
        if toc and not gone & linked:
            book.sections, book.toc = book.sections[1:], toc
    book.assets.append(asset)
    book._files[asset.key] = data
    book.metadata.coverAssetId = asset.id
    shown = {b.assetId for b in book.blocks()} | {asset.id}
    book.assets = [a for a in book.assets if a.id in shown]
    return book


def add_pages(book, choices, year=None, *, page_text=None):
    """Insert requested pages in reading order without changing any source block."""
    text = page_text or {}
    selected = set(choices)
    if (
        not selected <= set(CHOICES)
        or not text.keys() <= selected - {"title"}
        or not selected - {"title", "copyright"} <= text.keys()
        or any(not value for value in text.values())
    ):
        raise ValueError("Unknown page choice or missing page text")
    if not choices:
        return book
    book = book.model_copy(deep=True)
    book._files = dict(book._files)
    meta = book.metadata
    place = 1 if cover_section(book) else 0
    for key in CHOICES:
        if key not in selected:
            # Keep additions after earlier front matter already present in the file.
            if key in FRONT:
                roles = (
                    {"book-title", "author-name", "half-title"}
                    if key == "title"
                    else {key}
                )
                for i, section in enumerate(book.sections[place:], place):
                    if section.role != "front":
                        break
                    if any(
                        b.wordRole in roles or b.id in (key, key + "-page")
                        for b in section.blocks
                    ):
                        place = i + 1
                        break
            continue
        if key == "title":
            lines = [("book-title", meta.title), ("author-name", meta.author)]
            if meta.publisher:
                lines.append(("publisher", meta.publisher))
        elif key == "copyright" and key not in text:
            lines = [(key, line) for line in legal_lines(meta, year)]
        else:
            lines = []
        if key in BACK:
            book.sections.append(written(key, lines, text.get(key)))
        else:
            book.sections.insert(place, written(key, lines, text.get(key)))
            place += 1
    return book
