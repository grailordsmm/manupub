"""Manuscript evidence before line joining, then shared book-level role checks."""

import itertools
import re
from collections import Counter, defaultdict

from ..chapters import text_of
from ..markup import printed_number
from ..model import WarningItem
from ..word_chapters import BACK, FRONT, NUMBER, chapter_line, split_title
from ..word_elements import CONTENTS, ENTRY, NAMED, body_roles
from ..word_patterns import audit, contents, fingerprint, normalize
from ..word_structure import MARKER as NUMBER_ONLY
from ..word_structure import PART, element_counts, short, title_like
from .layout import ENDING, MARKER

SCENE = re.compile(r"(?:[*#•⁂❦◆~]\s*){3,}|[⁂❦◆]")
MATTER = {name: NAMED.get(name, name) for name in (FRONT | BACK) - CONTENTS}
FRONT_PAGES = {
    "book-title": "Title page",
    "dedication": "Dedication",
    "epigraph": "Epigraph",
    "contents-title": "Contents",
}
STARTS = {
    "chapter-title": "chapter",
    "part-title": "part",
    **{role: "front" if key in FRONT else "back" for key, role in MATTER.items()},
}


def front_page(body, meta, english):
    """Require a title match or a byline on a short, separate opening page."""
    values = [line.text.strip() for line in body]
    if not values or any(line.figure or line.ocr for line in body):
        return None
    title = values[0]
    if english and title.casefold() in CONTENTS:
        body[0].hint = "contents-title"
        for line in body[1:]:
            if not (ENTRY.search(line.text) or short(line.text)):
                break
            line.hint = "toc-entry"
        return "Contents"
    if len(body) > 5 or any(line.hint == "chapter-title" for line in body):
        return None
    if (
        english
        and len(body) <= 2
        and re.match(
            r"^(?:For (?:my |our |[A-Z])|To (?:my |our )|In (?:loving )?memory of |Dedicated to )",
            title,
        )
    ):
        for line in body:
            line.hint = "dedication"
    elif (
        len(body) in (2, 3)
        and values[-1].startswith(("—", "–"))
        and (title.startswith(("“", '"')) or "italic" in body[0].words[0].font.lower())
    ):
        for line in body:
            line.hint = "epigraph"
    elif (
        2 <= len(body) <= 4
        and short(title)
        and not (
            NUMBER.match(title) or PART.fullmatch(title) or title.casefold() in MATTER
        )
        and (normalize(title) == normalize(meta.title or "") or title_like(title))
        and (
            normalize(values[-1]) == normalize(meta.author or "")
            or english
            and values[-1].casefold().startswith("by ")
            and 1 <= len(values[-1].split()) - 1 <= 6
            and (
                title_like(values[-1][3:])
                or normalize(values[-1][3:]) == normalize(meta.author or "")
            )
        )
    ):
        body[0].hint, body[-1].hint = "book-title", "author-name"
        for line, role in zip(body[1:-1], ["subtitle", "tagline"]):
            line.hint = role
    return FRONT_PAGES.get(body[0].hint)


def verse_lines(body, width):
    """A cluster of short, unpunctuated lines inset from the surrounding prose."""
    left = min((l.left for l in body if not l.figure), default=0)
    cluster = []

    def finish():
        if len(cluster) >= 3 and sum(not ENDING.search(l.text) for l in cluster) >= 2:
            for line in cluster:
                line.hint = "verse"
        cluster.clear()

    for line in body:
        if cluster and (
            line.top - cluster[-1].bottom >= line.size * 0.8
            or abs(line.left - cluster[-1].left) > line.size
        ):
            finish()
        if (
            not (line.hint or line.figure or line.column or line.ocr)
            and line.left - left >= line.size * 1.5
            and line.right - line.left < 0.55 * width
            and len(line.words) <= 9
            and not MARKER.fullmatch(line.words[0].text)
        ):
            cluster.append(line)
        else:
            finish()
    finish()


def identify(reading):
    """Protect page boundaries and short display lines before reconstructing prose."""
    english = (reading.meta.language or "en").split("-")[0].lower() == "en"
    entries = []
    labels = set()
    occurrences = Counter()
    openings = []
    evidence = Counter()
    opening = True
    numbered = []
    plain_titles = defaultdict(list)
    for page, geometry in zip(reading.pages, reading.source.pages, strict=True):
        n = geometry.number
        if n in reading.front or n in reading.illustrated:
            continue
        body = [line for line in page if not line.running]
        if not body:
            continue
        if n <= 10 and opening and (front := front_page(body, reading.meta, english)):
            reading.front[n] = front
            entries.extend(
                normalize(ENTRY.sub("", l.text)) for l in body if l.hint == "toc-entry"
            )
            labels.update(entries)
            continue
        opening = False
        for i, line in enumerate(body):
            if line.figure or line.ocr or line.column:
                continue
            value = line.text.strip()
            key = value.casefold()
            if labels:
                occurrences[normalize(value)] += 1
            following = body[i + 1] if i + 1 < len(body) else None
            if line.evidence:
                evidence[line.evidence] += 1
                if line.hint == "chapter-title" and english and key in MATTER:
                    line.hint = MATTER[key]
                continue
            if SCENE.fullmatch(value):
                line.hint = "scene-break"
            elif (
                english
                and key in MATTER
                and (not i or line.top - body[i - 1].bottom >= line.size)
            ):
                line.hint = MATTER[key]
            elif english and PART.fullmatch(value):
                line.hint = "part-title"
            elif NUMBER.fullmatch(value) or (short(value) and chapter_line(value)):
                line.hint = "chapter-title"
            elif (
                following
                and not (following.figure or following.ocr)
                and len(following.words) >= 4
                and short(value)
                and line.right - line.left < geometry.widthPt * 0.5
                and not value.startswith(("“", '"', "—", "•", "["))
                and (not i or line.top - body[i - 1].bottom >= line.size)
            ):
                if (
                    not i
                    and NUMBER_ONLY.fullmatch(value)
                    and line.top > 0.09 * geometry.heightPt
                ):
                    numbered.append(line)
                elif any(c.isalpha() for c in value) and (
                    normalize(value) in labels
                    or following.top - line.bottom >= line.size * 0.7
                    or "bold" in line.words[0].font.lower()
                    or line.size > following.size * 1.1
                ):
                    line.hint = "candidate"
                elif not i and title_like(value) and ENDING.search(following.text):
                    plain_titles[round(line.top / 4), round(line.size)].append(line)
        if not (body[0].figure or body[0].ocr or body[0].column):
            openings.append(body[0])
        verse_lines(body, geometry.widthPt)
    # Plain, tightly spaced openings need corroboration from other pages.
    for group in plain_titles.values():
        if len({l.text for l in group}) >= 2:
            for line in group:
                line.hint = "candidate"
    if (
        len(numbered) >= 2
        and [printed_number(l.text) for l in numbered]
        == list(range(1, len(numbered) + 1))
        and not any(l.hint in STARTS for l in openings)
    ):
        for line in numbered:
            line.hint = "chapter-title"
        evidence["numberSequence"] = len(numbered)
    elif numbered:
        recover_numbers(openings, numbered, evidence)
    # Never invent text for a missing entry. Require the whole list to agree
    # with unique page openings, in order, before promoting a plain heading.
    if (
        len(entries) >= 2
        and len(entries) == len(labels)
        and all(occurrences[name] == 1 for name in labels)
    ):
        matches = [
            line
            for line in openings
            if (line.hint == "candidate" or line.hint in STARTS)
            and normalize(line.text) in labels
        ]
        if [normalize(line.text) for line in matches] == entries:
            for line in matches:
                if line.hint == "candidate":
                    line.hint = "chapter-title"
                    evidence["orderedContents"] += 1
    reading.stats["evidence"] = dict(evidence)


def recover_numbers(openings, numbered, evidence):
    """An isolated number must fill exactly one gap between explicit chapters."""
    plain = {id(line) for line in numbered}
    markers = [l for l in openings if l.hint in STARTS or id(l) in plain]
    for left, middle, right in zip(markers, markers[1:], markers[2:]):
        if not (
            id(middle) in plain
            and id(left) not in plain
            and id(right) not in plain
            and left.hint == right.hint == "chapter-title"
            and NUMBER.match(left.text)
            and NUMBER.match(right.text)
        ):
            continue
        number = printed_number(middle.text)
        if (
            number
            and printed_number(left.text) == number - 1
            and printed_number(right.text) == number + 1
        ):
            middle.hint = "chapter-title"
            evidence["numberGap"] += 1


def double_spacing(lines, width):
    """Recognize a repeated double-spaced baseline in full-width draft prose."""
    steps = Counter()
    for a, b in itertools.pairwise(lines):
        if (
            not (
                a.figure
                or b.figure
                or a.ocr
                or b.ocr
                or a.column
                or b.column
                or a.hint
                or b.hint
            )
            and min(a.right - a.left, b.right - b.left) >= width * 0.5
            and abs(a.size - b.size) < 0.5
            and 1.75 * a.size <= b.top - a.top <= 2.35 * a.size
            and not ENDING.search(a.text)
        ):
            steps[round(b.top - a.top)] += 1
    if steps:
        step, count = steps.most_common(1)[0]
        if count >= 3:
            return step
    return None


def pair_title(lines, i):
    """The label and its title share a heading even when aligned to the left."""
    if i + 2 >= len(lines):
        return False
    label, title, after = lines[i : i + 3]
    return (
        (NUMBER.fullmatch(label.text) or PART.fullmatch(label.text))
        and title.hint in (None, "candidate")
        and not (
            label.running or title.running or title.figure or title.ocr or after.figure
        )
        and label.column == title.column == after.column == 0
        and 0 <= title.top - label.bottom <= 3 * label.size
        and not NUMBER.match(title.text)
        and title.text.casefold() not in MATTER
        and (
            split_title(title.text, after.text)
            or title_like(title.text)
            and len(after.words) >= 4
        )
    )


def analyze(book, stats, candidates):
    """Apply shared role and anomaly rules without using Word calibration on PDFs."""
    blocks = [b for section in book.sections for b in section.blocks]
    text = [text_of(b) for b in blocks]
    styles = [book.styles.get(b.style) for b in blocks]
    visible = [i for i, s in enumerate(styles) if not s or s.sourceName != "margin"]
    roles = {i: b.wordRole for i, b in enumerate(blocks) if b.wordRole}
    chapters = {s.blocks[0].id: s.role for s in book.sections}
    starts = {
        i: chapters[b.id] for i, b in enumerate(blocks) if b.id in chapters and b.level
    }
    labels = {}
    issues = defaultdict(list)
    matches = contents(book, blocks, text, roles, labels, visible, issues)
    picks = {
        i: fingerprint(book, b) for i, b in enumerate(blocks) if b.id in candidates
    }
    repeated = Counter(picks.values())
    anchors = Counter(
        fingerprint(book, blocks[i]) for i in starts if starts[i] == "chapter"
    )
    review = {}
    for i, sig in picks.items():
        if i in matches:
            why = (
                "Matches a printed contents entry. Check whether this starts a chapter."
            )
        elif anchors[sig] >= 2:
            why = "Matches the style of other chapter headings in this PDF."
        elif repeated[sig] >= 2:
            why = "Several short lines share this layout before a passage of text."
        else:
            continue
        review[blocks[i].id] = why
        issues["chapter_review"].append(i)

    def separated(i):
        return not i or blocks[i - 1].bounds.page != blocks[i].bounds.page

    english = (book.metadata.language or "en").split("-")[0].lower() == "en"
    body_roles(
        blocks,
        text,
        styles,
        visible,
        roles,
        starts.copy(),
        labels,
        english,
        short,
        separated,
        set(),
    )
    for i, role in roles.items():
        blocks[i].wordRole = role
    audit_roles = roles.copy()
    for i, kind in starts.items():
        if kind == "chapter" and NUMBER_ONLY.fullmatch(text[i]):
            audit_roles[i] = "chapter-number"
    findings = audit(book, blocks, text, visible, audit_roles, starts, issues)
    duplicates = [
        i
        for prev, i in itertools.pairwise(visible)
        if len(text[i].split()) >= 8
        and text[i] == text[prev]
        and blocks[i].type == blocks[prev].type == "paragraph"
    ]
    if duplicates:
        findings.append(
            {
                "code": "pdf_repeated_text",
                "count": len(duplicates),
                "id": blocks[duplicates[0]].id,
                "message": "Two consecutive passages are identical. Both appear in the PDF, so both were kept.",
            }
        )
    messages = {
        "chapter_review": "Check the suggested chapter starts in Details before converting.",
        "chapter_gap": "The numbering skips a chapter or goes backwards. We kept the printed numbers.",
        "contents_missing": "Some contents entries have no matching heading. We kept the printed list and used the headings it found for navigation.",
    }
    refs = {b.id: b.sourceRef for b in blocks}
    for item in findings:
        if item["code"] in messages:
            item["message"] = messages[item["code"]]
        book.warnings.append(
            WarningItem(
                code=item["code"], sourceRef=refs[item["id"]], message=item["message"]
            )
        )
    stats.update(
        chapterReview=review, pdfFindings=findings, elementCounts=element_counts(book)
    )
