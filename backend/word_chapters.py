"""Conservative Word structure for direct exports. Keep source styles and runs."""

import re

from .numbers import ENGLISH, FIGURE, FOREIGN
from .word_styles import PROTECTED, reference_only

FRONT = {
    "contents",
    "table of contents",
    "foreword",
    "preface",
    "introduction",
    "prologue",
    "author’s note",
    "author's note",
}
BACK = {
    "other books",
    "author contact",
    "contact the author",
    "endnotes",
    "epilogue",
    "afterword",
    "acknowledgments",
    "acknowledgements",
    "about the author",
    "bibliography",
    "references",
    "appendix",
    "glossary",
    "index",
}

PREFIX = r"(?:chapter|ch\.?)\s+"
NUMBER = re.compile(rf"(?:{PREFIX}(?:{FIGURE}|{ENGLISH})|{FOREIGN})", re.IGNORECASE)
CHAPTER = re.compile(NUMBER.pattern + r"\b(.*)", re.IGNORECASE)


def chapter_line(text):
    """A marker may stand alone, introduce a title, or start a prose sentence."""
    match = CHAPTER.fullmatch(text)
    if not match:
        return False
    tail = match[1].strip()
    return not tail or tail[0] in ":–—-.“‘" or tail[0].isupper() or tail[0].isdigit()


def line(block):
    return "".join(r.text or "\n" for r in block.runs).strip()


def titled(value):
    """A short capitalized line, as a title below a chapter number would be."""
    words = value.split()
    return (
        0 < len(words) <= 8
        and "\n" not in value
        and value[0].isupper()
        and value[-1] not in '.,;:!?…”"’'
        and all(w[0].isupper() or len(w) <= 4 for w in words)
    )


def ends_sentence(value):
    return value.rstrip('”’"»)]').endswith((".", "!", "?"))


def split_title(value, following):
    """A short line between a chapter number and prose can use sentence case."""
    return (
        2 <= len(value.split()) <= 8
        and len(value) <= 80
        and value[0].isupper()
        and not re.search(r"[,;:\t\n.!?…”’]", value)
        and not re.match(PREFIX, value, re.IGNORECASE)
        and len(following.split()) >= 4
        and ends_sentence(following)
    )


def name_numbers(book):
    """Add the plain title line below a lone chapter number to its contents entry."""
    for section, node in zip(book.sections, book.toc, strict=True):
        marker, *rest = section.blocks
        if section.role != "chapter" or not NUMBER.fullmatch(line(marker)):
            continue
        shown = [b for b in rest if b.type != "paragraph" or line(b)][:2]
        if (
            len(shown) == 2
            and all(b.type == "paragraph" for b in shown)
            and (titled(line(shown[0])) or split_title(line(shown[0]), line(shown[1])))
            and not (
                shown[0].style and book.styles[shown[0].style].word_name in PROTECTED
            )
            and not reference_only(book.styles, shown[0].runs)
            and not any(r.href or r.target or r.noteId or r.br for r in shown[0].runs)
            and not titled(line(shown[1]))
            and not (shown[0].wordPosition and shown[0].wordPosition.boundary)
            and node.label == line(marker)
        ):
            node.label += " — " + line(shown[0])


def combine_headings(book):
    sections, nav = [], []
    for section, node in zip(book.sections, book.toc, strict=True):
        first = section.blocks[0]
        if sections and section.role == "chapter" and not first.wordPosition.boundary:
            previous = sections[-1]
            marker = previous.blocks[0]
            if (
                previous.role == "chapter"
                and NUMBER.fullmatch(line(marker))
                and all(
                    b.type == "paragraph" and not line(b) for b in previous.blocks[1:]
                )
                and not NUMBER.match(node.label)
                and not re.match(PREFIX, node.label, re.IGNORECASE)
                and node.label.casefold() not in FRONT | BACK
                and len(node.label) <= 100
                and not first.wordPosition.contentsEntry
                and not marker.wordPosition.contentsEntry
            ):
                nav[-1].label += " — " + node.label
                nav[-1].children.extend(node.children)
                previous.blocks.extend(section.blocks)
                continue
        sections.append(section)
        nav.append(node)
    book.sections, book.toc = sections, nav
    name_numbers(book)


def paginated_chapters(book):
    return sum(
        s.role == "chapter" and bool(s.blocks[0].wordPosition.boundary)
        for s in book.sections
    )


def title_page_author(book):
    lines = []
    for b in book.sections[0].blocks:
        if not b.wordPosition or b.wordPosition.region != 1:
            break
        if line(b):
            lines.append(b)
    if len(lines) != 2 or not all(b.style and b.type == "paragraph" for b in lines):
        return None
    title, author = (book.styles[b.style] for b in lines)
    name = line(lines[1])
    if (
        title.word_name in ("title", "book title")
        and author.word_name == "subtitle"
        and author.alignment == "center"
        and any(b.wordPosition and b.wordPosition.region > 1 for b in book.blocks())
        and re.fullmatch(r"[A-Z][\w’'-]+(?: [A-Z][\w’'-]+){1,3}", name)
        and not set(name.lower().split()).intersection(
            {
                "the",
                "an",
                "my",
                "our",
                "of",
                "a",
                "story",
                "novel",
                "memoir",
                "guide",
                "journey",
                "volume",
                "book",
                "edition",
                "and",
                "in",
                "to",
                "for",
                "life",
            }
        )
    ):
        return name
    return None


def empty_contents(book):
    """Fill only a standalone, empty contents page before the first chapter."""
    targets = {s.blocks[0].id for s in book.sections if s.role == "chapter"}
    chapters = [node for node in book.toc if node.target in targets]
    if not chapters:
        return {}
    groups = {}
    for section in book.sections:
        if section.role != "front":
            break
        for block in section.blocks:
            if block.wordPosition and (line(block) or block.type != "paragraph"):
                groups.setdefault(block.wordPosition.region, []).append(block)
    for group in groups.values():
        if (
            len(group) == 1
            and group[0].wordPosition.boundary
            and line(group[0]).casefold() in ("contents", "table of contents")
        ):
            return {group[0].id: chapters}
    return {}
