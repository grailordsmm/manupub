"""The chapter starts an author can check and correct before converting."""

import re

from .model import Node, Section
from .word_review import BACK_HEADS, FRONT_HEADS

STARTS = {
    "chapter-title",
    "chapter-number",
    "part-title",
    "part-number",
    *FRONT_HEADS,
    *BACK_HEADS,
}
OTHERS = {
    "body-paragraph",
    "opening-paragraph",
    "section-title",
    "subheading",
    "chapter-subtitle",
}
SUGGESTIONS = 200


def text_of(block):
    return " ".join("".join(r.text or " " for r in block.runs).split())


def entry(ident, label, detected):
    return {"id": ident, "label": label[:120], "detected": detected}


def titled(value):
    """A short line that reads like a title, not like a sentence."""
    return (
        0 < len(value) <= 80
        and any(c.isalpha() for c in value)
        and not value[0].islower()
        and not re.search(r"[.,;:!?…”\"’]$", value)
        and not re.search(r"(?:\t|\.{3,}|…)\s*\d+$", value)
        and len(value.split()) <= 12
    )


def stands_out(block, book):
    style = book.styles.get(block.style)
    texts = [r for r in block.runs if (r.text or "").strip()]
    return bool(
        all("bold" in r.marks for r in texts)
        or style
        and (style.alignment == "center" or (style.sizePt or 0) >= 14)
        or text_of(block).isupper()
        or any(r.style and (book.styles[r.style].sizePt or 0) >= 14 for r in texts)
    )


def limited(rows):
    """Keep every detected chapter and the first likely misses, in book order."""
    left = SUGGESTIONS
    result = []
    for row in rows:
        if not row["detected"]:
            if not left:
                continue
            left -= 1
        result.append(row)
    return result


def outline(book, review=None):
    """Chapter starts and likely misses when the source structure is kept."""
    if any(s.sections for s in book.sections):
        return []
    labels = {n.target: n.label for n in book.toc}
    rows = []
    for section in book.sections:
        for i, block in enumerate(section.blocks):
            value = text_of(block)
            if not value:
                continue
            if block.type == "heading" and not i and block.id in labels:
                rows.append(entry(block.id, labels[block.id], True))
            elif review and block.id in review:
                rows.append(
                    {**entry(block.id, value, False), "reviewReason": review[block.id]}
                )
            elif book.source.format == "pdf" and block.wordRole not in OTHERS:
                continue
            elif (
                block.type == "heading"
                or block.type == "paragraph"
                and titled(value)
                and stands_out(block, book)
            ) and not (block.wordPosition and block.wordPosition.contentsEntry):
                rows.append(entry(block.id, value, False))
    return limited(rows)


def word_outline(rows, toc):
    """The same list for a Word template, where roles decide the structure."""
    labels = {n.target: n.label for n in toc}
    result = []
    for row in rows:
        if not row["editable"] or not row["excerpt"]:
            continue
        if row["id"] in labels and row["role"] in STARTS:
            result.append(entry(row["id"], labels[row["id"]], True))
            if row.get("candidate", {}).get("action") == "apply_review":
                result[-1]["reviewReason"] = row["candidate"]["reason"]
        elif row.get("candidate", {}).get("action") == "suggest":
            result.append(
                {
                    **entry(row["id"], row["excerpt"], False),
                    "reviewReason": row["candidate"]["reason"],
                }
            )
        elif (
            row["role"] in OTHERS
            and titled(row["excerpt"])
            or row["role"] in OTHERS
            and re.fullmatch(r"[a-z][a-z ’-]{2,55}", row["excerpt"])
        ):
            result.append(entry(row["id"], row["excerpt"], False))
    return limited(result)


def word_overrides(rows, changes):
    """Express chapter choices as the role corrections templates understand."""
    result = {}
    for i, row in enumerate(rows):
        if row["id"] not in changes:
            continue
        if changes[row["id"]]:
            result[row["id"]] = "chapter-title"
            continue
        result[row["id"]] = "body-paragraph"
        # A number and the title below it form one chapter start.
        partner = {
            "chapter-number": "chapter-title",
            "part-number": "part-title",
        }.get(row["role"])
        following = next((r for r in rows[i + 1 : i + 2]), None)
        if (
            partner
            and following
            and following["role"] == partner
            and following["editable"]
            and following["id"] not in changes
        ):
            result[following["id"]] = "body-paragraph"
    return result


def preserve_structure(book, structured):
    """Carry inferred chapter boundaries across without applying template styles."""
    original = {
        s.blocks[0].id
        for s in book.sections
        if s.role == "chapter" and s.blocks[0].level == 1
    }
    additions = {}
    for s in structured.sections:
        first = s.blocks[0]
        if first.id in original:
            continue
        if s.role == "chapter" or (
            s.role in ("front", "back")
            and first.level == 1
            and first.wordRole in FRONT_HEADS + BACK_HEADS
        ):
            additions[first.id] = s.role
    nested = {b.id for b in structured.blocks() if b.level == 2 and b.id in original}
    result = apply_outline(book, dict.fromkeys(additions, True), nested=nested)
    if additions:
        for section in result.sections:
            if section.blocks[0].id in additions:
                section.role = additions[section.blocks[0].id]
        labels = {n.target: n.label for n in structured.toc}
        for node in result.toc:
            if node.target in additions:
                node.label = labels.get(node.target, node.label)
    return result


def rename_chapters(book, names):
    """Rename contents entries on a copy. The heading in the text stays as written."""
    if not names:
        return book
    book = book.model_copy(deep=True)
    book._files = dict(book._files)
    pending = list(book.toc)
    while pending:
        node = pending.pop()
        node.label = names.get(node.target, node.label)
        pending.extend(node.children)
    return book


def apply_outline(book, changes, *, nested=()):
    """Move chapter starts on a copy. Text, order and styling stay as they are."""
    if not changes and not nested:
        return book
    book = book.model_copy(deep=True)
    book._files = dict(book._files)
    labels = {}

    def collect(nodes):
        for node in nodes:
            labels[node.target] = node.label
            collect(node.children)

    collect(book.toc)
    known = {block.id for block in book.blocks()}
    if not changes.keys() <= known:
        raise ValueError("Unknown chapter choice")
    sections = []
    for old in book.sections:
        for i, block in enumerate(old.blocks):
            choice = changes.get(block.id)
            starts = not i
            if block.id in nested and sections:
                block.level = 2
                starts = False
            elif choice is True:
                block.type, block.level = "heading", 1
                if book.source.format == "pdf":
                    block.wordRole = "chapter-title"
                    labels[block.id] = text_of(block)
                labels.setdefault(block.id, text_of(block))
                starts = True
            elif choice is False:
                block.type, block.level = "paragraph", None
                if book.source.format == "pdf":
                    block.wordRole = "body-paragraph"
                labels.pop(block.id, None)
                starts = not sections
            if (
                book.source.format == "pdf"
                and choice is not None
                and i + 1 < len(old.blocks)
            ):
                following = old.blocks[i + 1]
                if following.wordRole in ("body-paragraph", "opening-paragraph"):
                    following.wordRole = (
                        "opening-paragraph" if choice else "body-paragraph"
                    )
            if starts:
                heading = block.type == "heading"
                role = old.role if not i and choice is None else None
                sections.append(
                    Section(
                        id=f"c{len(sections) + 1}",
                        role=role or ("chapter" if heading else "front"),
                        sourceRef=block.sourceRef,
                        blocks=[],
                    )
                )
                # EPUB pages such as a dedication may be left out of the contents.
                if block.id not in labels and (
                    book.source.format != "epub" or len(sections) == 1
                ):
                    labels[block.id] = book.metadata.title or "Front matter"
            sections[-1].blocks.append(block)
    toc, stack = [], []
    for section in sections:
        for i, block in enumerate(section.blocks):
            if block.id not in labels:
                continue
            level = 1 if not i else block.level or 2
            node = Node(label=labels[block.id], target=block.id)
            while stack and stack[-1][0] >= level:
                stack.pop()
            (stack[-1][1].children if stack else toc).append(node)
            stack.append((level, node))
    book.sections, book.toc = sections, toc
    return book
