"""Local Word preset analysis. Work only on top-level blocks in reading order."""

import itertools
import re
from collections import Counter, defaultdict

from .model import Block, Cell, Node, Run, Section, WarningItem
from .notes import link_typed_notes
from .numbers import ENGLISH
from .verse import LONGEST, stanzas
from .word_chapters import (
    BACK,
    FRONT,
    PREFIX,
    ends_sentence,
    split_title,
    title_page_author,
)
from .word_elements import (
    DATELINE,
    NAMED,
    PRESS,
    body_roles,
    opening_roles,
)
from .word_layout import typography
from .word_patterns import CALIBRATION, audit, heading_series, infer
from .word_review import review
from .word_styles import SPECIAL, WORD_ROLES, reference_only

NUMBER = r"(?:[1-9]\d{0,2}|(?=[ivxlc]+$)l?x{0,3}(?:ix|iv|v?i{0,3})|" + ENGLISH + ")"
MARKER = re.compile(rf"(?:{PREFIX})?" + NUMBER, re.IGNORECASE)
PART = re.compile(r"part\s+" + NUMBER + r"(?:\s*[:—-]\s*.+)?", re.IGNORECASE)
LEGAL = re.compile(
    r"^(?:©|\(c\)\s*\d{4}|copyright(?:\s+©|\s+\d{4}|$)|all rights reserved\b|isbn(?:-1[03])?[\s:]+[\d-]|first published\b|published by\b|no part of this (?:book|publication)\b)",
    re.IGNORECASE,
)


SMALL = {
    "a",
    "an",
    "and",
    "at",
    "by",
    "for",
    "from",
    "in",
    "of",
    "on",
    "or",
    "the",
    "to",
    "with",
}
# A time that opens a passage without a full date.
MOMENT = re.compile(
    r"(?:early |late )?(?:spring|summer|autumn|fall|winter)(?:,?\s+(?:of\s+)?\d{4})?"
    r"|(?:\w+(?:[ -]\w+)?)\s+(?:years?|months?|weeks?|days?|hours?)\s+(?:earlier|later|ago|before|after)"
    r"|(?:the\s+)?(?:next|following|previous)\s+(?:day|morning|evening|night|week|month|year|spring|summer|autumn|winter)"
    r"|present day|now|then|before|after",
    re.IGNORECASE,
)
PROSE = ("opening-paragraph", "body-paragraph", "dialogue")
# Leading space carries meaning in these.
SPACED = ("verse", "list", "table", "toc-entry")


def short(value):
    return bool(
        value
        and len(value) <= 90
        and len(value.split()) <= 12
        and "\n" not in value
        and value[-1] not in ".,;:!?"
    )


def title_like(value):
    words = value.split()
    return (
        short(value)
        and value[0].isupper()
        and all(w[0].isupper() or w.lower() in SMALL or w.isdigit() for w in words)
    )


def _title_page(meta, opening, text, roles, boundary, display, english):
    first = opening[0]
    title = text[first]
    if meta.title and title.casefold() == meta.title.casefold():
        roles[first] = "book-title"
    if roles.get(first) not in (None, "book-title"):
        return
    if first not in roles and (
        not short(title)
        or MARKER.fullmatch(title)
        or PART.fullmatch(title)
        or title.casefold() in FRONT | BACK
    ):
        return

    looks_like_title = first in roles or title_like(title) or display(first)
    for pos, i in enumerate(opening[1:4], 1):
        value = text[i]
        if roles.get(i) in ("copyright", "dedication", "publisher"):
            break
        following = roles.get(opening[pos + 1]) if pos + 1 < len(opening) else None
        byline = (
            english
            and short(value)
            and re.fullmatch(r"by\s+.{2,80}", value, re.IGNORECASE)
        )
        name = (
            not roles.get(i)
            and title_like(value)
            and 2 <= len(value.split()) <= 5
            and not value.casefold().startswith(("the ", "a ", "an "))
        )
        # A page that holds only a title and a name may leave the name uncapitalized.
        name = name or (
            boundary
            and len(opening) == 2
            and not roles.get(i)
            and (first in roles or title.isupper())
            and re.fullmatch(r"[^\W\d_]+(?:[ .’'-]+[^\W\d_]+){1,3}", value)
            and not SMALL & {*value.casefold().split()}
        )
        adjacent = following in ("copyright", "dedication", "publisher") or (
            pos + 1 == len(opening) and boundary
        )
        if (
            byline
            or roles.get(i) == "author-name"
            or (name and adjacent and looks_like_title)
        ):
            roles[first] = "book-title"
            roles[i] = "author-name"
            if not meta.author or meta.author.lower() == "python-docx":
                meta.author = re.sub(r"^by\s+", "", value, flags=re.IGNORECASE)
            if pos == 2 and short(text[opening[1]]) and opening[1] not in roles:
                roles[opening[1]] = "subtitle"
            break
    if looks_like_title and (
        (len(opening) == 1 and boundary)
        or any(roles.get(i) in ("copyright", "dedication") for i in opening[1:5])
    ):
        roles[first] = "book-title"
    if roles.get(first) == "book-title":
        meta.title = meta.title or title


def element_counts(book):
    return dict(Counter(b.wordRole for b in book.blocks() if b.wordRole))


TITLE_PAGE = {"book-title", "subtitle", "tagline", "author-name", "publisher"}


def clean_typing(book):
    """Drop spacing typed by hand, on a copy, so that a design can set its own.

    Blank lines and leading tabs go. A blank line that stands out from the
    manuscript's usual spacing marks a pause in the story, so one is kept.
    """
    if book.source.format not in ("doc", "docx"):
        return book
    book = book.model_copy(deep=True)
    linked = {r.target for b in book.blocks() for r in b.runs if r.target}
    linked |= {b.captionId for b in book.blocks() if b.captionId}
    pending = list(book.toc)
    while pending:
        node = pending.pop()
        linked.add(node.target)
        pending.extend(node.children)

    def blank(b):
        return (
            b.type == "paragraph"
            and b.id not in linked
            and not any((r.text or "").strip() or r.noteId for r in b.runs)
        )

    def usual_gap(gaps):
        spaced = [g for g in gaps if g]
        if 2 * len(spaced) <= len(gaps):
            return 0
        return Counter(spaced).most_common(1)[0][0]

    gaps = {}
    for section in book.chapters():
        before, count = None, 0
        found = gaps.setdefault(section.id, [])
        for b in section.blocks:
            if blank(b):
                count += 1
                continue
            if before in PROSE and b.wordRole in PROSE:
                found.append(count)
            before, count = b.wordRole, 0
    whole = usual_gap([g for found in gaps.values() for g in found])
    for section in book.chapters():
        # Authors change habits between chapters. A short one follows the book.
        found = gaps[section.id]
        usual = usual_gap(found) if len(found) >= 4 else whole
        kept, waiting = [], []
        apart = set()
        for b in section.blocks:
            if blank(b):
                waiting.append(b)
                continue
            if (
                len(waiting) > usual
                and kept
                and kept[-1].wordRole in PROSE
                and b.wordRole in PROSE
            ):
                kept.append(waiting.pop(0))
            if waiting:
                apart.add(b.id)
            # A page break typed on a dropped line belongs to the text after it.
            here = b.wordPosition
            if here and not here.boundary:
                here.boundary = next(
                    (
                        w.wordPosition.boundary
                        for w in waiting
                        if w.wordPosition and w.wordPosition.boundary
                    ),
                    None,
                )
            waiting = []
            kept.append(b)
            if b.type in ("paragraph", "heading") and b.wordRole not in SPACED:
                while b.runs and b.runs[0].text is not None:
                    b.runs[0].text = b.runs[0].text.lstrip()
                    if b.runs[0].text:
                        break
                    del b.runs[0]
        section.blocks = join_stanzas(kept, apart, linked) or section.blocks
    unwrap_lines(book, linked)
    typed_tables(book, linked)
    link_typed_notes(book)
    book.sections = [part for s in book.sections for part in after_title_page(s)]
    return book


def join_stanzas(blocks, apart, linked):
    """Set the lines of a stanza in one paragraph, with a break after each line."""
    kept = []
    for b in blocks:
        last = kept[-1] if kept else None
        if (
            last is not None
            and last.type == b.type == "paragraph"
            and last.wordRole == b.wordRole == "verse"
            and b.id not in apart
            and b.id not in linked
            and not (b.wordPosition and b.wordPosition.boundary)
        ):
            last.runs += [Run(**{"break": True}), *b.runs]
        else:
            kept.append(b)
    return kept


def typed_tables(book, linked):
    """Turn three or more rows of tabbed columns into a table of the same words."""

    def columns(b):
        if (
            b.type != "paragraph"
            or b.wordRole not in ("table", *PROSE)
            or b.id in linked
            or any(r.text is None for r in b.runs)
        ):
            return None
        if b.wordRole != "table" and not re.fullmatch(
            # A pair of short names or figures, never a line of dialogue.
            r"[^\t]{1,40}(?<![.!?,:;”\"])\t+[^\t]{1,40}(?<![.!?,:;”\"])",
            "".join(r.text for r in b.runs).strip(),
        ):
            return None
        cells = [[]]
        for r in b.runs:
            for n, part in enumerate(re.split(r"\t+", r.text)):
                if n:
                    cells.append([])
                if part:
                    cells[-1].append(r.model_copy(update={"text": part}))
        whole = all("".join(r.text for r in cell).strip() for cell in cells)
        return cells if whole and 2 <= len(cells) <= 8 else None

    def build(rows):
        """Keep fewer than three rows as they were typed."""
        if len(rows) < 3:
            return [b for b, _ in rows]
        found = [
            [
                Cell(
                    blocks=[
                        Block(
                            id=f"{b.id}-cell{n}",
                            type="paragraph",
                            sourceRef=b.sourceRef,
                            runs=runs,
                        )
                    ]
                )
                for n, runs in enumerate(cells)
            ]
            for b, cells in rows
        ]
        update = {"type": "table", "wordRole": "table", "runs": [], "rows": found}
        return [rows[0][0].model_copy(update=update)]

    count = 0
    for section in book.chapters():
        kept, rows = [], []
        for b in [*section.blocks, None]:
            cells = columns(b) if b else None
            if rows and (not cells or len(cells) != len(rows[0][1])):
                count += len(rows) >= 3
                kept += build(rows)
                rows = []
            if cells:
                rows.append((b, cells))
            elif b:
                kept.append(b)
        section.blocks = kept
    if count:
        book.warnings.append(
            WarningItem(
                code="typed_table",
                sourceRef=book.sections[0].sourceRef,
                message="Columns typed with tabs became a table. Check its cells in the preview.",
            )
        )


def unwrap_lines(book, linked):
    """Rejoin prose pasted with a paragraph or line break after every printed line.

    Only a manuscript that does this throughout qualifies. Joining adds one space
    and never removes a character, not even a hyphen at the end of a line.
    """

    def words(b):
        return "".join(r.text or "\n" for r in b.runs)

    def continues(a, b):
        """A full-width line that stops mid-sentence, then a lowercase start."""
        a, b = a.rstrip(), b.lstrip()
        return (
            38 <= len(a) <= 110
            and not ends_sentence(a)
            and a[-1] not in ":;"
            and b[:1].islower()
        )

    def joinable(a, b):
        return (
            a.type == b.type == "paragraph"
            and a.wordRole in PROSE
            and b.wordRole == "body-paragraph"
            and b.id not in linked
            and a.style is not None
            and book.styles[a.style].alignment == book.styles[b.style].alignment
            and not (b.wordPosition and b.wordPosition.blanksBefore)
        )

    pairs = wrapped = breaks = soft = 0
    for section in book.chapters():
        for a, b in itertools.pairwise(section.blocks):
            if joinable(a, b):
                pairs += 1
                wrapped += continues(words(a), words(b))
        for b in section.blocks:
            if b.wordRole in PROSE:
                parts = words(b).split("\n")
                breaks += len(parts) - 1
                soft += sum(continues(x, y) for x, y in itertools.pairwise(parts))
    paragraphs = wrapped >= 8 and wrapped >= 0.4 * pairs
    lines = soft >= 4 and soft >= 0.5 * breaks
    if not paragraphs and not lines:
        return
    for section in book.chapters():
        if lines:
            for b in section.blocks:
                if b.wordRole not in PROSE:
                    continue
                for n, r in enumerate(b.runs):
                    if (
                        r.br
                        and 0 < n < len(b.runs) - 1
                        and continues(
                            "".join(x.text or "\n" for x in b.runs[:n]).split("\n")[-1],
                            "".join(x.text or "\n" for x in b.runs[n + 1 :]),
                        )
                    ):
                        glue = "" if (b.runs[n - 1].text or "").endswith("-") else " "
                        b.runs[n] = Run(text=glue)
                b.runs = [r for r in b.runs if r.br or r.text or r.noteId]
        if paragraphs:
            kept = []
            last = ""
            for b in section.blocks:
                if kept and joinable(kept[-1], b) and continues(last, words(b)):
                    if not last.rstrip().endswith("-"):
                        kept[-1].runs.append(Run(text=" "))
                    kept[-1].runs.extend(b.runs)
                else:
                    kept.append(b)
                last = words(b)
            section.blocks = kept
    book.warnings.append(
        WarningItem(
            code="lines_joined",
            sourceRef=book.sections[0].sourceRef,
            message="Lines that were broken by hand, as in text pasted from a PDF, became whole paragraphs. Check the paragraph breaks.",
        )
    )


def after_title_page(section):
    """Give text on the page after the title page a file of its own.

    Not every reader follows a page break inside a file. The new part has no
    contents entry because it has no heading.
    """
    if section.role != "front" or section.sections:
        return [section]
    for i, (before, b) in enumerate(itertools.pairwise(section.blocks), 1):
        if before.wordRole in TITLE_PAGE and b.wordPosition and b.wordPosition.boundary:
            rest = Section(
                id=section.id + "-after",
                role="front",
                sourceRef=b.sourceRef,
                blocks=section.blocks[i:],
            )
            return [
                section.model_copy(update={"blocks": section.blocks[:i]}),
                *after_title_page(rest),
            ]
    return [section]


def poems(blocks, text, visible, roles, styles, profile, separated, taken):
    """Lines typed as separate paragraphs that together form a stanza."""
    groups, members = [], []

    def bold(i):
        return all("bold" in r.marks for r in blocks[i].runs if r.text)

    def heads(i, following=None):
        """A title typed directly above the first line of its poem."""
        return title_like(text[i]) and (
            following is None
            or separated(i)
            or bold(i) != bold(following)
            or not title_like(text[following])
        )

    for i in visible:
        b = blocks[i]
        lines = text[i].split("\n")
        if (
            b.type != "paragraph"
            or b.level
            or i in roles
            or i in taken
            or any(r.href or r.target for r in b.runs)
            or len(text[i]) > 100 * len(lines)
        ):
            groups.append(None)
            members.append([])
            continue
        gap = separated(i) or bool(b.wordPosition and b.wordPosition.blanksBefore)
        broken = (
            len(lines) > 1
            or bool(members and len(members[-1]) == 1)
            and ("\n" in text[members[-1][0]])
        )
        # A long line is prose. It also ends the poem above it.
        if any(len(line) > LONGEST for line in lines):
            groups.append(None)
            members.append([])
        elif gap or broken or not groups or not groups[-1]:
            if groups and len(members[-1]) == 1 and heads(members[-1][0]):
                groups[-1] = None
            groups.append(lines)
            members.append([i])
        elif len(members[-1]) == 1 and heads(members[-1][0], i):
            groups[-1] = None
            groups.append(lines)
            members.append([i])
        else:
            groups[-1] += lines
            members[-1].append(i)

    def set_apart(group):
        """The author gave these lines another shape than the prose."""

        def differs(i):
            s = styles[i]
            words = [r for r in blocks[i].runs if r.text and r.text.strip()]
            return bool(
                s
                and s.alignment == "center" != profile.get("alignment")
                or s
                and (s.leftIndentPt or 0) >= 14
                or words
                and all("italic" in r.marks for r in words)
            )

        return all(map(differs, members[group]))

    return {i for g in stanzas(groups, set_apart=set_apart) for i in members[g]}


def repeated_openings(blocks, text, visible, roles, freq, plain, separated, display):
    """Chapter openings that only their repetition can establish, with a reason."""
    found = {}
    names = Counter()
    for pos, i in enumerate(visible[:-1]):
        value, after = text[i], visible[pos + 1]
        before = visible[pos - 1] if pos else None
        where = blocks[i].wordPosition
        alone = (
            before is None
            or separated(i)
            or bool(where and where.blanksBefore)
            or display(i)
        )
        if (
            i in roles
            or not plain(i)
            or not short(value)
            or MARKER.fullmatch(value)
            or value.casefold() in FRONT | BACK
            or not plain(after)
            or separated(after)
            or len(text[after].split()) < 6
            or not ends_sentence(text[after])
            or (
                before is not None
                and not separated(i)
                and before not in roles
                and not ends_sentence(text[before])
            )
        ):
            continue
        if DATELINE.fullmatch(value) or MOMENT.fullmatch(value):
            found[i] = "time"
        elif (
            title_like(value) and len(value.split()) <= 3 and freq[value.casefold()] > 1
        ):
            found[i] = "name"
            names[value.casefold()] += 1
        elif (
            alone
            and value[0].islower()
            and re.fullmatch(r"[^\W\d_][^\W\d_ ’'-]*(?: [^\W\d_’'-]+){0,6}", value)
        ):
            found[i] = "lowercase"
    if len(names) < 2 or names.total() < 4:
        found = {i: kind for i, kind in found.items() if kind != "name"}
    if len(found) < 3:
        return {}
    reasons = {
        "time": "One of several dates or times that open a passage.",
        "name": "A name that returns above several passages, like a narrator.",
        "lowercase": "One of several short lowercase lines set apart before prose.",
    }
    return {i: reasons[kind] for i, kind in found.items()}


def prepare(book, *, overrides=None, rows=None, findings=None):
    """Return a presentation copy and reviewable role assignments, never edited text."""
    if book.source.format not in ("doc", "docx") or any(
        s.sections for s in book.sections
    ):
        return book, []
    derived = book.model_copy(deep=True)
    blocks = [b for section in derived.sections for b in section.blocks]
    text = ["".join(r.text or "\n" for r in b.runs).strip() for b in blocks]
    visible = [i for i, b in enumerate(blocks) if text[i] or b.type != "paragraph"]
    if not visible:
        return book, []
    styles = [book.styles.get(b.style) for b in blocks]
    names = [s.word_name if s else "" for s in styles]
    citations = {
        i
        for i in visible
        if blocks[i].type == "paragraph"
        and names[i] not in WORD_ROLES
        and reference_only(book.styles, blocks[i].runs)
    }
    roles = {i: blocks[i].wordRole for i in visible if blocks[i].wordRole in TITLE_PAGE}
    starts = {}
    labels = {}
    english = (book.metadata.language or "en").split("-")[0].lower() == "en"

    positions = [b.wordPosition for b in blocks]
    profile = typography(book)
    large = 1.2 * (profile.get("sizePt") or 12.5)
    regions = {}
    for i in visible:
        if positions[i]:
            regions.setdefault(positions[i].region, []).append(i)

    def separated(i):
        return bool(positions[i] and positions[i].boundary)

    def plain(i):
        b = blocks[i]
        return (
            b.type == "paragraph"
            and i not in citations
            and not any(r.href or r.target or r.noteId or r.br for r in b.runs)
        )

    def display(i):
        s = styles[i]
        pos = positions[i]
        layout = book.source.wordLayout
        centered_page = (
            pos
            and layout
            and 1 <= pos.section <= len(layout.sections)
            and layout.sections[pos.section - 1].vertical == "center"
            and len(regions.get(pos.region, [])) <= 3
        )
        return bool(
            centered_page
            or (pos and pos.blanksBefore >= 2 and title_like(text[i]))
            or (
                s
                and (
                    s.alignment == "center"
                    or (s.sizePt or 0) >= large
                    or any(
                        r.style and (book.styles[r.style].sizePt or 0) >= large
                        for r in blocks[i].runs
                    )
                    or (s.beforePt or 0) >= 12
                )
            )
            or (blocks[i].runs and all("bold" in r.marks for r in blocks[i].runs))
        )

    for i in visible:
        if blocks[i].level == 1:
            starts[i] = "chapter"
        elif plain(i) and names[i] in WORD_ROLES:
            roles[i] = WORD_ROLES[names[i]]
            if roles[i] in ("part-title", "chapter-title"):
                starts[i] = "part" if roles[i] == "part-title" else "chapter"

    # A manuscript may use Heading 2 as its highest recurring level.
    levels = Counter(b.level for b in blocks if b.level)
    if levels and min(levels) > 1 and levels[min(levels)] >= 3 and not starts:
        for i in visible:
            if blocks[i].level == min(levels) and short(text[i]):
                starts[i] = "chapter"
    meta = derived.metadata
    first = visible[0]
    # One opening Heading 1 above repeated Heading 2 is the title of the book.
    ones = [i for i in visible if blocks[i].level == 1]
    twos = [i for i in visible if blocks[i].level == 2 and short(text[i])]
    if len(ones) == 1 and ones == [first] and len(twos) >= 3:
        between = [i for i in visible if first < i < twos[0]]
        if (
            not (set(starts) - {first})
            and short(text[first])
            and not MARKER.fullmatch(text[first])
            and not PART.fullmatch(text[first])
            and not re.match(PREFIX, text[first], re.IGNORECASE)
            and text[first].casefold() not in FRONT | BACK
            and len(between) <= 4
            and all(plain(i) and short(text[i]) for i in between)
        ):
            del starts[first]
            starts.update(dict.fromkeys(twos, "chapter"))
            roles[first] = "book-title"
            meta.title = meta.title or text[first]

    def subtitle_before_prose(pos):
        if pos + 1 >= len(visible):
            return False
        sub, body = visible[pos : pos + 2]
        if not (
            plain(sub)
            and not separated(sub)
            and sub not in starts
            and plain(body)
            and not separated(body)
            and body not in roles
            and len(text[body].split()) >= 3
            and ends_sentence(text[body])
        ):
            return False
        if sub in roles:
            return roles[sub] in ("subtitle", "chapter-subtitle")
        value = text[sub]
        if (
            not value[0].isupper()
            or MARKER.fullmatch(value)
            or PART.fullmatch(value)
            or re.match(PREFIX, value, re.IGNORECASE)
            or value.casefold() in FRONT | BACK
            or (english and LEGAL.match(value))
        ):
            return False
        if short(value):
            return True
        return (
            len(value) <= 100
            and len(value.split()) <= 14
            and (
                display(sub)
                or all("italic" in r.marks for r in blocks[sub].runs if r.text)
            )
        )

    # Read the whole group before a sentence-ending tagline stops the front scan.
    def four_line_title(offset):
        group = visible[offset : offset + 5]
        if len(group) < 4:
            return
        title, sub, intro, author = group[:4]
        expected = ("book-title", "subtitle", "tagline", "author-name")
        if any(
            not plain(i)
            or roles.get(i) not in (None, role)
            or names[i] in SPECIAL
            or (i != title and separated(i))
            or MARKER.fullmatch(text[i])
            or text[i].casefold() in FRONT | BACK
            or (english and (LEGAL.match(text[i]) or PRESS.fullmatch(text[i])))
            for i, role in zip(group, expected)
        ):
            return
        if not (
            title in roles
            or short(text[title])
            or display(title)
            or (meta.title and text[title].casefold() == meta.title.casefold())
        ):
            return
        if not short(text[sub]) and sub not in roles:
            return
        if (
            len(text[intro]) > 150
            or len(text[intro].split()) > 22
            or (
                english
                and intro not in roles
                and re.match(
                    r"^(For my |To my |Dedicated to |In memory of |By )", text[intro]
                )
            )
        ):
            return
        name = (
            re.sub(r"^by\s+", "", text[author], flags=re.IGNORECASE)
            if english
            else text[author]
        )
        explicit = (
            author in roles
            or name != text[author]
            or (meta.author and name.casefold() == meta.author.casefold())
        )
        if not explicit and not (
            title_like(name)
            and 2 <= len(name.split()) <= 5
            and not SMALL.intersection(name.casefold().split())
            and not re.match(PREFIX, name, re.IGNORECASE)
        ):
            return
        if not explicit and len(group) > 4:
            after = group[4]
            # Two unstyled chapter openings can otherwise look like title,
            # subtitle, tagline and an author whose name is the next heading.
            if (
                title not in roles
                and sub not in roles
                and subtitle_before_prose(offset + 1)
                and subtitle_before_prose(offset + 4)
            ):
                return
            if not (
                separated(after)
                or after in starts
                or MARKER.fullmatch(text[after])
                or (title_like(text[title]) and title_like(text[after]))
                or LEGAL.match(text[after])
                or PRESS.fullmatch(text[after])
            ):
                return
        roles.update(zip(group[:4], expected, strict=True))
        meta.title = meta.title or text[title]
        if not meta.author or meta.author.lower() == "python-docx":
            meta.author = name

    half = (
        len(visible) > 1
        and separated(visible[1])
        and text[first].casefold() == text[visible[1]].casefold()
    )
    four_line_title(1 if half else 0)
    opening = []
    # Legal boilerplate can contain full sentences before the next front page.
    legal_region = None
    for i in visible[:24]:
        if i in starts or blocks[i].level:
            break
        if plain(i):
            value = text[i]
            if english and separated(i) and LEGAL.match(value):
                group = regions[positions[i].region]
                if (
                    len(group) <= 12
                    and group[-1] != visible[-1]
                    and all(
                        plain(j)
                        and not MARKER.fullmatch(text[j])
                        and text[j].casefold() not in FRONT | BACK
                        and not text[j].startswith(("For ", "To ", "Dedicated to "))
                        for j in group
                    )
                ):
                    legal_region = positions[i].region
            if legal_region and positions[i] and positions[i].region == legal_region:
                roles.setdefault(i, "copyright")
            if i not in roles and (
                MARKER.fullmatch(value)
                or (english and value.casefold() in FRONT | BACK)
                or (
                    len(value.split()) >= 5
                    and ends_sentence(value)
                    and not LEGAL.match(value)
                    and not value.startswith(
                        (
                            "For ",
                            "To ",
                            "In memory of ",
                            "Dedicated to ",
                            "In loving memory of ",
                        )
                    )
                )
            ):
                break
            opening.append(i)
    for i in opening:
        value = text[i]
        if i in roles:
            continue
        if english and LEGAL.match(value):
            roles[i] = "copyright"
        elif (
            english
            and len(value) <= 180
            and not value.lower().startswith(
                ("for my part", "to my surprise", "to my knowledge", "to my mind")
            )
            and re.match(
                r"^(?:(?:For|To) (?:my |our |the memory of |[A-Z])|Dedicated to |In (?:loving )?memory of )",
                value,
            )
            and (i != first or not title_like(value) or value.startswith("For "))
        ):
            roles[i] = "dedication"
        elif meta.author and value.casefold() == meta.author.casefold():
            roles[i] = "author-name"

    if opening:
        last = visible.index(opening[-1])
        after = visible[last + 1] if last + 1 < len(visible) else None
        boundary = after is not None and (
            after in starts or MARKER.fullmatch(text[after])
        )
        title_region = next(iter(regions.values()), [])
        if (
            english
            and len(title_region) in (3, 4)
            and PRESS.fullmatch(text[title_region[-1]])
            and text[title_region[-1]].casefold() != "other books"
        ):
            roles[title_region[-1]] = "publisher"
            title_region = title_region[:-1]
        if (
            len(regions) > 1
            and len(title_region) <= 3
            and all(i in opening and short(text[i]) for i in title_region)
        ):
            _title_page(meta, title_region, text, roles, True, display, english)
        else:
            _title_page(meta, opening, text, roles, boundary, display, english)

    byline = title_page_author(book)
    if byline and len(visible) > 1:
        roles[visible[1]] = "author-name"

    # A short credited quotation in the opening is distinct from narrative dialogue.
    for i in opening:
        if (
            i not in roles
            and len(text[i]) <= 300
            and re.match(r"[“\"][^”\"]+[”\"][.\s]*[-—–]\s*[^\W\d_]", text[i])
        ):
            roles[i] = "epigraph"
    for pos, i in enumerate(opening[:-1]):
        credit = opening[pos + 1]
        if (
            i not in roles
            and credit not in roles
            and not separated(credit)
            and text[i].startswith(("“", '"'))
            and text[credit].startswith(("—", "–"))
            and len(text[credit]) < 90
        ):
            roles[i] = roles[credit] = "epigraph"
    opening_roles(
        blocks,
        text,
        names,
        visible,
        regions,
        roles,
        starts,
        meta,
        english,
        _title_page,
        display,
    )
    verse = poems(
        blocks,
        text,
        visible,
        roles,
        styles,
        profile,
        separated,
        starts.keys() | citations,
    )
    roles.update(dict.fromkeys(verse, "verse"))
    # Only a book made of poems takes the line above one as a chapter title.
    poetry = len(verse) >= 0.4 * len(visible) and "chapter" not in starts.values()
    # In a numbered manuscript, a displayed time shift inside a passage does
    # not compete with the chapter sequence. Reserve it before guessing titles.
    if english and "chapter" in starts.values():
        for i, nxt in itertools.pairwise(visible):
            if (
                i != first
                and i not in starts
                and i not in roles
                and plain(i)
                and not separated(i)
                and MOMENT.fullmatch(text[i])
                and len(text[i].split()) >= 2
                and styles[i]
                and styles[i].alignment == "center"
                and plain(nxt)
                and not separated(nxt)
                and len(text[nxt].split()) >= 5
            ):
                roles[i] = "section-title"
    # Consecutive standalone numbers are usually a list or a contents fragment.
    adjacent_markers = set()
    for i, j in itertools.pairwise(visible):
        if (
            plain(i)
            and plain(j)
            and not separated(j)
            and MARKER.fullmatch(text[i])
            and MARKER.fullmatch(text[j])
        ):
            adjacent_markers.update((i, j))
    markers = [
        i
        for i in visible
        if plain(i)
        and i not in roles
        and i not in adjacent_markers
        and MARKER.fullmatch(text[i])
    ]
    freq = Counter(text[i].casefold() for i in visible)
    candidates = []
    isolated = []

    # With no page breaks a repeated pair can identify subsequent chapters.
    pairs = {
        i
        for pos, i in enumerate(visible)
        if i not in roles
        and plain(i)
        and title_like(text[i])
        and (
            pos == 0
            or separated(i)
            or roles.get(visible[pos - 1]) in TITLE_PAGE
            or ends_sentence(text[visible[pos - 1]])
        )
        and subtitle_before_prose(pos + 1)
    }

    for pos, i in enumerate(visible):
        value = text[i]
        key = value.casefold()
        nxt = visible[pos + 1] if pos + 1 < len(visible) else None
        if roles.get(i) in ("contents-title", "toc-entry") or i in adjacent_markers:
            continue
        # Reserve the second display line before it can become a competing chapter.
        if (
            nxt is not None
            and not MARKER.fullmatch(value)
            and subtitle_before_prose(pos + 1)
        ):
            if (
                i not in starts
                and i not in roles
                and plain(i)
                and (
                    i == first
                    or separated(i)
                    or roles.get(visible[pos - 1]) in TITLE_PAGE
                    or (len(pairs) >= 2 and i in pairs)
                )
                and (title_like(value) or (short(value) and display(i)))
                and key not in FRONT | BACK
                and not PART.fullmatch(value)
            ):
                starts[i] = "chapter"
            if (
                starts.get(i) == "chapter"
                and key not in FRONT | BACK
                and not PART.fullmatch(value)
            ) or roles.get(i) == "chapter-title":
                roles[nxt] = "chapter-subtitle"
        if i not in starts and (
            not plain(i) or (i in roles and roles[i] != "chapter-number")
        ):
            continue
        if english and key in FRONT | BACK:
            starts[i] = "front" if key in FRONT else "back"
        elif english and PART.fullmatch(value):
            starts[i] = "part"
        elif (
            nxt is not None
            and english
            and MARKER.fullmatch(value)
            and (
                i in starts
                or roles.get(i) == "chapter-number"
                or (
                    freq[key] == 1
                    and (
                        len(markers) >= 2
                        or display(i)
                        or title_like(text[nxt])
                        or value.isupper()
                        and len(value) > 1
                    )
                )
            )
        ):
            starts[i] = "chapter"
            if (
                (plain(nxt) or blocks[nxt].level == 1)
                and not separated(nxt)
                and (nxt not in roles or roles[nxt] == "chapter-title")
                and not MARKER.fullmatch(text[nxt])
                and not re.match(PREFIX, text[nxt], re.IGNORECASE)
                and text[nxt].casefold() not in FRONT | BACK
                and (
                    (blocks[nxt].level == 1 and short(text[nxt]))
                    or title_like(text[nxt])
                    or (
                        short(text[nxt])
                        and text[nxt][0].isupper()
                        and subtitle_before_prose(pos + 2)
                    )
                    or (
                        pos + 2 < len(visible)
                        and plain(visible[pos + 2])
                        and split_title(text[nxt], text[visible[pos + 2]])
                    )
                    or roles.get(nxt) == "chapter-title"
                    or (short(text[nxt]) and display(nxt))
                )
            ):
                roles[i] = "chapter-number"
                roles[nxt] = "chapter-title"
                starts.pop(nxt, None)
                labels[i] = value + " — " + text[nxt]
        elif (
            i not in starts
            and nxt is not None
            and short(value)
            and value[0].isupper()
            and not MARKER.fullmatch(value)
            # A narrator's name can head several chapters, each on a new page.
            and (freq[key] == 1 or separated(i) or i == first)
            and plain(nxt)
            and not separated(nxt)
            and (
                len(text[nxt].split()) >= (3 if separated(i) else 5)
                and ends_sentence(text[nxt])
                or english
                and (separated(i) or display(i) or i == first)
                and DATELINE.fullmatch(text[nxt])
                or poetry
                and nxt in verse
                and (separated(i) or display(i))
            )
            and (
                display(i)
                or separated(i)
                or value.isupper()
                or i == first
                or not text[i - 1]
                or ends_sentence(text[i - 1])
                or roles.get(i - 1)
                in ("author-name", "copyright", "dedication", "book-title")
            )
        ):
            if title_like(value) or display(i) or separated(i):
                candidates.append(i)
            elif (
                (i == first or (positions[i] and positions[i].blanksBefore))
                and not re.match(PREFIX, value, re.IGNORECASE)
                and len(value.split()) <= 8
                and not re.search(r"[,;:\t]", value)
            ):
                isolated.append(i)
    # Sentence case alone is weak. Require repeated isolated lines followed by prose.
    if len(isolated) >= 2 and "chapter" not in starts.values():
        candidates.extend(isolated)
    for i in candidates:
        if (
            len(candidates) >= 2 or separated(i) or display(i) or text[i].isupper()
        ) and i not in roles:
            starts[i] = "chapter"

    # Do not interpret ordinary chapter prose as front matter.
    boundary = min(
        (i for i in starts if roles.get(i) != "book-title"), default=len(blocks)
    )
    for i in list(roles):
        if (
            i >= boundary
            and roles[i] in ("copyright", "dedication", "author-name", "epigraph")
            and names[i] not in WORD_ROLES
        ):
            del roles[i]
    # Keep verified standalone front matter separate without promoting every page.
    front_labels = {
        "contents-title": "Contents",
        "copyright": "Copyright",
        "dedication": "Dedication",
        "epigraph": "Epigraph",
    }
    for group in regions.values():
        i = group[0]
        if i >= boundary or not separated(i):
            continue
        if (
            english
            and plain(i)
            and len(group) <= 3
            and i not in roles
            and re.match(r"^(?:For|To) [A-Z]", text[i])
            and len(text[i]) < 100
        ):
            roles[i] = "dedication"
        if roles.get(i) in front_labels:
            starts[i] = "front"
            labels[i] = front_labels[roles[i]]
    if roles.get(first) == "half-title":
        starts[first] = "front"
        labels[first] = "Half title"
    for i, role in roles.items():
        if role in ("book-title", "contents-title") and (
            i in starts or role == "contents-title"
        ):
            starts[i] = "front"
            labels[i] = text[i]
    issues = defaultdict(list)
    signals = infer(
        book,
        blocks,
        text,
        visible,
        roles,
        starts,
        labels,
        plain,
        short,
        profile,
        issues,
    )
    # Dates, narrators and lowercase titles are weak alone and need repetition.
    guessed = {}
    if CALIBRATION["candidates"] and "chapter" not in starts.values():
        guessed = repeated_openings(
            blocks, text, visible, roles, freq, plain, separated, display
        )
        starts.update(dict.fromkeys(guessed, "chapter"))
    for i, reason in guessed.items():
        roles[i] = "chapter-title"
        signals[i] = {
            "pattern": "repeated_opening",
            "patternScore": None,
            "action": "apply_review",
            "reason": reason,
        }
        issues["chapter_review"].append(i)
    if english:
        heading_series(
            book, blocks, text, visible, roles, starts, labels, plain, display
        )
        # A run of short profile labels in an appendix is not a second
        # chapter series. Keep explicit page starts and other named back matter.
        appendix = False
        for i in visible:
            if starts.get(i) == "back":
                appendix = text[i].casefold() == "appendix"
            elif appendix and starts.get(i) == "chapter":
                if blocks[i].level == 1 or separated(i):
                    appendix = False
                else:
                    starts.pop(i)
                    labels.pop(i, None)
                    roles[i] = "section-title"
        for pos, i in enumerate(visible):
            if i in starts or i in roles or not plain(i) or not pos:
                continue
            prev = visible[pos - 1]
            if (
                i < boundary
                and roles.get(prev) == "copyright"
                and not separated(i)
                and i == prev + 1
                and styles[i]
                and styles[prev]
                and styles[i].alignment == styles[prev].alignment
                and (
                    re.fullmatch(r"isbn(?:-1[03])?\s*:?", text[i], re.IGNORECASE)
                    or (
                        len(text[i].split()) <= 6
                        and not ends_sentence(text[prev])
                        and text[i][0].islower()
                        and ends_sentence(text[i])
                    )
                )
            ):
                roles[i] = "copyright"
    # Repeated bold chapter openings should not be demoted as isolated subheads.
    if len(candidates) >= 3 and not any(blocks[j].level for j in visible):
        for i in candidates:
            if i in starts and all("bold" in r.marks for r in blocks[i].runs if r.text):
                roles.setdefault(i, "chapter-title")
    body_roles(
        blocks,
        text,
        styles,
        visible,
        roles,
        starts,
        labels,
        english,
        short,
        separated,
        citations,
        listed={
            i
            for i, s in signals.items()
            if s["pattern"].startswith("contents_") and i not in starts
        },
        chapters=sum(kind == "chapter" for kind in starts.values()),
        size=profile.get("sizePt") or 11,
        run_styles=book.styles,
    )
    for i, b in enumerate(blocks):
        if i in starts:
            role = starts[i]
            if i not in labels:
                b.type, b.level = "heading", 1
                key = text[i].casefold()
                if role in ("front", "back") and key in FRONT | BACK:
                    roles[i] = NAMED.get(key, key.replace(" ", "-"))
                elif roles.get(i) not in ("other-books", "part-number"):
                    roles[i] = "part-title" if role == "part" else "chapter-title"
            elif roles.get(i) in ("chapter-number", "part-number"):
                b.type, b.level = "paragraph", None
        elif roles.get(i) == "toc-entry":
            b.type, b.level = "paragraph", None
        elif roles.get(i) in ("chapter-title", "part-title"):
            b.type, b.level = "heading", 1
    if findings is not None:
        findings.extend(audit(book, blocks, text, visible, roles, starts, issues))
    review(
        blocks,
        text,
        roles,
        names,
        {**WORD_ROLES, **SPECIAL},
        starts,
        labels,
        overrides or {},
        rows,
        signals,
    )
    return _assemble(book, derived, blocks, text, roles, starts, labels)


def _assemble(book, derived, blocks, text, roles, starts, labels):
    """Keep each original block once and rebuild navigation at inferred boundaries."""
    meta = derived.metadata
    derived.sections = []
    derived.toc = []
    stack = []
    decisions = []
    front_label = meta.title or "Front matter"
    if any(b.wordRole == "book-title" for b in book.sections[0].blocks):
        front_label = "Title page"
    for i, b in enumerate(blocks):
        if i in roles:
            b.wordRole = roles[i]
        # Summarize ordinary prose separately to bound the analysis response.
        if b.wordRole and b.wordRole not in ("body-paragraph", "opening-paragraph"):
            decision = {"id": b.id, "role": b.wordRole, "sourceRef": b.sourceRef}
            if b.wordPosition:
                decision["position"] = b.wordPosition.model_dump(exclude_none=True)
            decisions.append(decision)
        if i == 0 or i in starts:
            section = Section(
                id=f"c{len(derived.sections) + 1}",
                role=starts.get(i, "front"),
                sourceRef=b.sourceRef,
                blocks=[],
            )
            derived.sections.append(section)
            label = labels.get(i, text[i]) if i in starts else front_label
            node = Node(label=label, target=b.id)
            derived.toc.append(node)
            stack = [(1, node)]
        elif b.level and b.level > 1:
            while len(stack) > 1 and stack[-1][0] >= b.level:
                stack.pop()
            node = Node(label=text[i], target=b.id)
            stack[-1][1].children.append(node)
            stack.append((b.level, node))
        section.blocks.append(b)
    if [(b.id, b.runs) for b in derived.blocks()] != [
        (b.id, b.runs) for b in book.blocks()
    ]:
        raise ValueError("Word structure changed manuscript content")
    derived.references()
    return derived, decisions
