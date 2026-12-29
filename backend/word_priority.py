"""Resolve conflicting Word outlines before either reader preview is built."""

import itertools
import re

from .markup import printed_number
from .word_chapters import BACK, CHAPTER, FRONT, chapter_line, ends_sentence, line
from .word_styles import HEADING


def _opening_page(shown, styles, meta):
    """A short title and byline on their own page can share a stray outline."""
    group = []
    for b, value in shown:
        if b.wordPosition.region != 1:
            break
        if (
            b.type not in ("heading", "paragraph")
            or b.wordPosition.contentsEntry
            or value.casefold() in FRONT | BACK
            or chapter_line(value)
            or re.match(r"^part\s+(?:\d+|[ivxlcdm]+|one)\b", value, re.IGNORECASE)
            or not value
            or len(value) > 100
            or len(value.split()) > 12
            or any(r.href or r.target or r.noteId for r in b.runs)
        ):
            return False
        group.append((b, value))
        if len(group) > 3:
            return False
    if len(group) not in (2, 3) or len(group) == len(shown):
        return False
    following, label = shown[len(group)]
    if (
        not following.level
        or not following.wordPosition.boundary
        or not chapter_line(label)
    ):
        return False
    if not any(b.level for b, _ in group) and not group[0][1].endswith(":"):
        return False
    byline = group[-1][1]
    author = re.sub(r"^by\s+", "", byline, flags=re.IGNORECASE)
    if not (
        byline != author
        or author.casefold() == (meta.author or "").casefold()
        or (
            all(styles[b.style].alignment == "center" for b, _ in group)
            and re.fullmatch(
                r"[A-Z][\w’'-]+(?: (?:[A-Z]\.|[A-Z][\w’'-]+)){1,3}", author
            )
        )
    ):
        return False
    title = group[0][1]
    if len(group) == 3 and title.endswith(":"):
        title += " " + group[1][1]
    meta.title = meta.title or title
    if not meta.author or meta.author.lower() == "python-docx":
        meta.author = author
    roles = ["book-title", "author-name"]
    if len(group) == 3:
        roles.insert(1, "subtitle")
    for (b, _), role in zip(group, roles, strict=True):
        b.type, b.level, b.wordRole = "paragraph", None, role
    return True


def _prose_run(shown, pos):
    """A long sentence followed by more heading-styled sentences is prose."""
    end = pos
    while end < len(shown):
        b, value = shown[end]
        if (
            b.level != shown[pos][0].level
            or b.wordPosition.boundary
            or b.wordPosition.contentsEntry
            or not ends_sentence(value)
            or chapter_line(value)
        ):
            break
        end += 1
    return end if end > pos + 1 else pos


def prioritize_outline(blocks, styles, meta):
    """Resolve conflicting outline levels before constructing either rendition."""
    shown = [(b, value) for b in blocks if (value := line(b)) or b.type != "paragraph"]
    title_page = _opening_page(shown, styles, meta)
    numbered = []
    for pos, (b, value) in enumerate(shown):
        if not b.level or b.wordPosition.contentsEntry:
            continue
        if value in {"***", "* * *", "⁂", "#"}:
            b.type, b.level = "sceneBreak", None
            continue
        if (
            (match := CHAPTER.fullmatch(value))
            and (
                not match[1].strip()
                or match[1].strip().startswith((":", "—", "–", "-"))
            )
            and len(value) <= 100
            and (number := printed_number(value))
            and not any(r.href or r.target or r.noteId for r in b.runs)
        ):
            numbered.append((pos, number))

    # Require successive numbers with intervening text. A contents list or
    # an isolated nested "Chapter 1" is insufficient evidence for promotion.
    chapters = set()
    for (i, n), (j, m) in itertools.pairwise(numbered):
        if m != n + 1 or j == i + 1:
            continue
        first, second = shown[i][0], shown[j][0]
        if not (
            first.wordPosition.boundary
            and second.wordPosition.boundary
            or first.level == 1
            or second.level == 1
        ):
            continue
        if any(len(value.split()) >= 5 for _, value in shown[i + 1 : j]):
            chapters.update((i, j))
    if not chapters:
        return title_page

    first_chapter, last_chapter = min(chapters), max(chapters)
    appendix_levels = None
    prose_end = 0
    for pos, (b, value) in enumerate(shown):
        if pos in chapters:
            b.level = 1
            appendix_levels = None
        elif b.level and value.casefold() in BACK:
            appendix_levels = (
                [] if value.casefold() == "appendix" and pos > last_chapter else None
            )
        elif appendix_levels is not None and b.level:
            if b.wordPosition.boundary and b.level == 1:
                appendix_levels = None
            else:
                # Nest under Appendix without skipping levels or pushing
                # already-correct second-level headings down unnecessarily.
                while appendix_levels and appendix_levels[-1] >= b.level:
                    appendix_levels.pop()
                appendix_levels.append(b.level)
                b.level = min(6, 1 + len(appendix_levels))
        elif (
            pos > first_chapter
            and b.level
            and not b.wordPosition.contentsEntry
            and not b.wordPosition.boundary
            and ends_sentence(value)
            and not chapter_line(value)
        ):
            if pos >= prose_end and len(value.split()) > 12:
                prose_end = _prose_run(shown, pos)
            if pos < prose_end or (
                not HEADING.fullmatch(styles[b.style].sourceName.casefold())
                and not any("bold" in r.marks for r in b.runs)
                and styles[b.style].alignment != "center"
            ):
                b.type, b.level = "paragraph", None
    return title_page
