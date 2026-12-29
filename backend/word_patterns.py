"""Book-local evidence for Word templates. No manuscript data persists here."""

import json
import re
import unicodedata
from collections import Counter, defaultdict
from pathlib import Path
from statistics import median

from .markup import printed_number
from .word_chapters import BACK, FRONT, NUMBER, PREFIX
from .word_elements import ENTRY

CALIBRATION = json.loads(
    Path(__file__).with_name("word_calibration.json").read_text(encoding="utf8")
)
REASONS = {
    "contents_ordered": "Matches a unique entry in the same order as other chapters.",
    "contents_single": "Matches a contents entry, but its level is uncertain.",
    "chapter_style": "This looks like your other chapter headings.",
    "repeated_display": "Shares a distinctive layout with other short lines before prose.",
    "other_display": "This line looks different from nearby chapter headings.",
    "short_span": "Resembles a heading, but little text follows before the next heading.",
}


def estimate(group, key):
    """Laplace-smoothed frequency on separate synthetic examples. Abstain on sparse cells."""
    right, total = CALIBRATION[group].get(key, (0, 0))
    if total < 20:
        return None
    return round((right + 1) / (total + 2), 4)


def policy(score):
    if score is None or score < 0.70:
        return "keep"
    if score < 0.85:
        return "suggest"
    return "apply_review" if score < 0.95 else "apply"


def normalize(value):
    value = unicodedata.normalize("NFKC", value).casefold()
    return " ".join(re.sub(r"[—–‑-]", " ", value).split())


def close_style(candidate, common):
    """Allow a small size or spacing drift only when a book has a clear majority."""
    if common is None:
        return False
    differences = [j for j in range(len(common)) if candidate[j] != common[j]]
    return len(differences) == 1 and (
        differences[0] == 1
        and abs(candidate[1] - common[1]) <= 1
        or differences[0] in (5, 6)
        and abs(candidate[differences[0]] - common[differences[0]]) <= 2
    )


def fingerprint(book, b):
    """Effective typography, independent of style IDs and how runs were split."""
    style = book.styles.get(b.style)
    if not style:
        return None
    fonts = Counter()
    for r in b.runs:
        if not (r.text or "").strip():
            continue
        run = book.styles.get(r.style, style)
        fonts[
            (
                run.fontFamily or style.fontFamily,
                round((run.sizePt or style.sizePt or 0) * 2) / 2,
                "bold" in r.marks,
                "italic" in r.marks,
            )
        ] += len(r.text)
    if not fonts:
        return None
    return (
        *fonts.most_common(1)[0][0],
        style.alignment or "left",
        round(style.beforePt or 0),
        round(style.afterPt or 0),
        round(style.indentPt or 0),
        round(style.leftIndentPt or 0),
    )


def ordered_core(values):
    """Positions present in every longest increasing subsequence."""
    from bisect import bisect_left

    def ranks(seq):
        tails = []
        for v in seq:
            pos = bisect_left(tails, v)
            if pos == len(tails):
                tails.append(v)
            else:
                tails[pos] = v
            yield pos + 1

    left = list(ranks(values))
    right = list(ranks(-v for v in reversed(values)))[::-1]
    longest = max(left, default=0)
    possible = [
        (v, l)
        for v, l, r in zip(values, left, right, strict=True)
        if l + r - 1 == longest
    ]
    counts = Counter(l for _, l in possible)
    return {v for v, l in possible if counts[l] == 1}


def contents(book, blocks, text, roles, labels, visible, issues):
    """Look up exact labels only. Ambiguous and reversed matches cannot promote text."""
    entries, targets = defaultdict(list), defaultdict(set)
    subordinate = set()
    for i in visible:
        if roles.get(i) == "toc-entry":
            key = normalize(ENTRY.sub("", text[i]))
            if key:
                entries[key].append(i)
                style = book.styles.get(blocks[i].style)
                if style and re.fullmatch(r"toc\s*[2-9]", style.word_name):
                    subordinate.add(key)
        elif blocks[i].type in ("paragraph", "heading") and text[i]:
            targets[normalize(text[i])].add(i)
            if i in labels:
                targets[normalize(labels[i])].add(i)
    matched = []
    for key, lines in entries.items():
        if not targets[key]:
            issues["contents_missing"].append(lines[0])
        elif len(lines) != 1 or len(targets[key]) != 1:
            issues["contents_ambiguous"].append(lines[0])
        elif key not in subordinate:
            matched.append(next(iter(targets[key])))
    if matched != sorted(matched):
        issues["contents_order"].append(matched[0])
        return ordered_core(matched)
    return set(matched)


def heading_series(book, blocks, text, visible, roles, starts, labels, plain, display):
    """Recover mixed-style members of a series anchored by real top-level headings."""
    inferred = {w.sourceRef for w in book.warnings if w.code == "inferred_heading"}
    anchors = {
        i
        for i in visible
        if blocks[i].level == 1
        and blocks[i].sourceRef not in inferred
        and starts.get(i) == "chapter"
        and i not in labels
    }
    if len(anchors) < 3:
        return
    # A repeated phrase plus a varying title is stronger than a shared first word.
    words = {i: text[i].split() for i in visible if 0 < len(text[i]) <= 90}
    prefixes = defaultdict(set)
    for i in anchors & words.keys():
        parts = words[i]
        for n in range(2, min(5, len(parts))):
            if all(w.isalpha() for w in parts[:n]) and not re.match(
                PREFIX, text[i], re.IGNORECASE
            ):
                prefixes[" ".join(parts[:n]).casefold()].add(" ".join(parts).casefold())
    known = {prefix for prefix, titles in prefixes.items() if len(titles) >= 3}
    if not known:
        return
    counts = Counter(" ".join(v).casefold() for v in words.values())
    series = set()
    for i, parts in words.items():
        if not any(
            " ".join(parts[:n]).casefold() in known
            for n in range(2, min(5, len(parts)))
        ):
            continue
        if i in anchors:
            series.add(i)
            continue
        if (
            not plain(i)
            or "\t" in text[i]
            or "\n" in text[i]
            or (blocks[i].wordPosition and blocks[i].wordPosition.contentsEntry)
            or roles.get(i) not in (None, "list")
            or counts[" ".join(parts).casefold()] != 1
            or len(parts) > 9
            or not parts[0][0].isupper()
            or not (
                display(i)
                or (
                    blocks[i].wordPosition
                    and (
                        blocks[i].wordPosition.boundary
                        or blocks[i].wordPosition.blanksBefore
                    )
                )
            )
            or not all(
                re.fullmatch(r"(?:[A-Z]\.){2,}", w)
                or w == "&"
                or w.casefold() in {"of", "on", "in", "and", "the", "a", "to", "for"}
                or (w[0].isupper() and re.fullmatch(r"[\w’'-]+", w))
                for w in parts
            )
        ):
            continue
        series.add(i)
    # A line in a contents list or a group of short labels lacks a body.
    span = 0
    for i in reversed(visible):
        if i in series:
            if i not in anchors and span < 40:
                series.remove(i)
            else:
                starts[i] = "chapter"
                roles[i] = "chapter-title"
            span = 0
        elif blocks[i].level and blocks[i].sourceRef not in inferred:
            span = 0
        else:
            span += sum(
                len((r.text or "").split()) for b in blocks[i].walk() for r in b.runs
            )

    # A lone inferred number just inside a named section is subordinate.
    # Never downgrade an explicit heading or a number paired with its own title.
    parent = None
    for pos, i in enumerate(visible):
        if i in series:
            parent = pos
        elif i in starts:
            if (
                parent is not None
                and pos - parent <= 2
                and (pos == parent + 1 or len(text[visible[pos - 1]].split()) <= 30)
                and blocks[i].sourceRef in inferred
                and i not in labels
                and NUMBER.fullmatch(text[i])
                and not (blocks[i].wordPosition and blocks[i].wordPosition.boundary)
            ):
                starts.pop(i)
                blocks[i].level = 2
                roles[i] = "section-title"
            parent = None


def infer(
    book, blocks, text, visible, roles, starts, labels, plain, short, profile, issues
):
    """Use independent chapter anchors, with no feedback from newly proposed chapters."""
    matches = contents(book, blocks, text, roles, labels, visible, issues)
    anchors = {
        i
        for i in starts
        if starts[i] == "chapter"
        and (
            blocks[i].level == 1 or roles.get(i) in ("chapter-number", "chapter-title")
        )
    }
    ordered = len(matches & anchors) >= 2
    sizes = profile.get("sizePt") or 11
    prints = {i: fingerprint(book, blocks[i]) for i in visible if len(text[i]) <= 120}
    known = Counter(prints.get(i) for i in anchors)
    common, count = known.most_common(1)[0] if known else (None, 0)
    if count < 3 or count < 0.75 * len(anchors):
        common = None
    prose = {
        fingerprint(book, blocks[i])
        for i in visible
        if len(text[i].split()) >= 10 and i not in starts
    }
    eligible = {}
    for pos, i in enumerate(visible[:-1]):
        value = text[i]
        if (
            i in starts
            or i in roles
            or not plain(i)
            or not short(value)
            or not any(c.isalpha() for c in value)
            or value.casefold() in FRONT | BACK
            or value.startswith(("“", '"', "—", "•", "["))
            or re.match(
                r"^(?:\d+[.)]|fig(?:ure)?\.?|table|isbn|by)\s", value, re.IGNORECASE
            )
            or "\t" in value
        ):
            continue
        j = visible[pos + 1]
        if (
            not plain(j)
            or j in starts
            or j in roles
            or len(text[j].split()) < 4
            or (blocks[j].wordPosition and blocks[j].wordPosition.boundary)
        ):
            continue
        sig = prints.get(i)
        if sig is None:
            continue
        _, size, bold, italic, align, before, _, indent, left = sig
        cues = sum(
            (size >= 1.18 * sizes, bold, italic, align == "center", before >= 12)
        )
        distinctive = sig not in prose and cues >= 2 and not (indent or left)
        eligible[i] = (sig, distinctive)

    repeated = Counter(sig for sig, distinct in eligible.values() if distinct)
    # Count surrounding prose in a single pass. A brief aside inside a long
    # chapter is weak evidence, even if the author reused the heading style.
    spans = Counter()
    boundary = None
    for i in visible:
        if i in starts or (i in eligible and eligible[i][1]):
            boundary = i
        elif boundary is not None and plain(i):
            spans[boundary] += len(text[i].split())
    usual = median([spans[i] for i in anchors]) if anchors else 0
    # In an unstyled TOC, nested fragments can look exactly like chapters.
    # Only infer a repeated long section after two complete paragraphs.
    sustained = set()
    previous = None
    paragraphs = 0
    for i in visible:
        if i in matches or i in starts:
            if previous is not None and paragraphs >= 2:
                sustained.add(previous)
            previous = i if i in matches else None
            paragraphs = 0
        elif (
            plain(i)
            and len(text[i].split()) >= 8
            and text[i].rstrip('”"’').endswith((".", "?", "!"))
        ):
            paragraphs += 1
    if previous is not None and paragraphs >= 2:
        sustained.add(previous)
    signals = {}
    for i, (sig, distinct) in eligible.items():
        if i in matches:
            key = "contents_ordered" if ordered else "contents_single"
        elif distinct and (known[sig] >= 2 or close_style(sig, common)):
            key = "chapter_style"
        elif distinct and repeated[sig] >= 3:
            key = "other_display" if anchors else "repeated_display"
        else:
            continue
        if i not in matches and spans[i] < max(20, usual * 0.2):
            key = "short_span"
        score = estimate("candidates", key)
        action = policy(score)
        reason = REASONS[key]
        if (
            key == "contents_single"
            and not anchors
            and CALIBRATION["candidates"]
            and len(sustained) >= 3
            and i in sustained
        ):
            action = "apply_review"
            score = None
            reason = "Matches the contents and several other headings followed by sustained prose. Check the section level."
        signals[i] = {
            "pattern": key,
            "patternScore": score,
            "action": action,
            "reason": reason,
        }
        if action in ("apply", "apply_review"):
            starts[i] = "chapter"
            roles[i] = "chapter-title"
        if action in ("apply_review", "suggest"):
            issues["chapter_review"].append(i)
    return signals


MESSAGES = {
    "contents_missing": "Some entries in the original contents have no matching heading. Check the chapter list.",
    "contents_ambiguous": "A contents entry has more than one possible match. Check the chapter list.",
    "contents_order": "The original contents and the manuscript list headings in different orders.",
    "chapter_review": "Check the suggested chapter starts before converting.",
    "chapter_gap": "The chapter numbers change unexpectedly. Check the chapter list.",
    "chapter_duplicate": "A chapter number occurs more than once within a part.",
    "chapter_style_change": "A chapter heading uses different formatting from the other chapters.",
    "chapter_length": "One chapter is unusually short. Check where it starts and ends.",
    "level_jump": "A heading may be out of place. Check the order of sections.",
    "indent_change": "A body paragraph has an unusual first-line indent.",
    "extra_break": "Consecutive page breaks may have left a blank page in the original.",
    "author_position": "An author line appears inside a chapter. Check the title page and author details.",
}


def audit(book, blocks, text, visible, roles, starts, issues):
    """Advisory checks only. Report a count and first location per issue, never book text."""
    seen = set()
    last = depth = 0
    headings, indents, lengths = {}, {}, Counter()
    chapter = None
    for i in visible:
        b = blocks[i]
        if i in starts:
            chapter = i if starts[i] == "chapter" else None
            depth = 1
        if starts.get(i) == "part":
            seen.clear()
            last = 0
        if chapter == i:
            headings[i] = fingerprint(book, b)
            lengths[i] = 0
            value = text[i]
            if (
                roles.get(i) == "chapter-number"
                or re.match(PREFIX, value, re.IGNORECASE)
                or re.match(r"^\d+[.)]\s", value)
            ):
                number = printed_number(value.rstrip(")"))
                if number:
                    if number in seen:
                        issues["chapter_duplicate"].append(i)
                    elif last and number != last + 1:
                        issues["chapter_gap"].append(i)
                    seen.add(number)
                    last = number
        elif chapter is not None:
            lengths[chapter] += len(text[i].split())
            if roles.get(i) == "author-name":
                issues["author_position"].append(i)
        if b.level:
            if b.level > depth + 1:
                issues["level_jump"].append(i)
            depth = b.level
        if roles.get(i) == "body-paragraph" and b.style and len(text[i].split()) >= 8:
            indents[i] = round(book.styles[b.style].indentPt or 0)
    for values, minimum, key in [
        (headings, 4, "chapter_style_change"),
        (indents, 8, "indent_change"),
    ]:
        if len(values) >= minimum:
            common, count = Counter(values.values()).most_common(1)[0]
            if count >= 0.75 * len(values):
                issues[key].extend(
                    i
                    for i, v in values.items()
                    if v != common and (key != "indent_change" or abs(v - common) >= 12)
                )
    if len(lengths) >= 4:
        typical = median(lengths.values())
        if typical >= 100:
            issues["chapter_length"].extend(
                i for i, n in lengths.items() if n < typical / 5
            )
    layout = book.source.wordLayout
    result = [
        {
            "code": key,
            "count": len(items),
            "id": blocks[items[0]].id,
            "message": MESSAGES[key],
        }
        for key, items in issues.items()
        if items
    ]
    if layout and layout.extraBreaks:
        result.append(
            {
                "code": "extra_break",
                "count": layout.extraBreaks,
                "message": MESSAGES["extra_break"],
            }
        )
    return result
