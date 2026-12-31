"""Recognize poems from their printed or typed lines, for Word and PDF alike.

Only the wording and length of the lines count here. Each caller first makes
sure that the author ended these lines on purpose.
"""

import re

LONGEST = 75
TERMINAL = re.compile(r"[.!?…][\"'”’»)\]*]*$")
RUNNING = re.compile(r"[,;:—–][\"'”’»)\]*]*$")
SPOKEN = re.compile(r"^[“\"'‘«].*[”\"'’»]$|^[—–]\s*\w")
ITEM = re.compile(
    r"^(?:[•▪◦●■*–—-]|\d{1,3}[.)]|[a-zA-Z][.)])\s|\t|\.{3,}\s*\d|\s\d{1,4}$"
)
MEASURE = re.compile(
    r"\b(?:cups?|tsp|tbsp|teaspoons?|tablespoons?|pinch|handfuls?|grams?|ounces?|oz"
    r"|pounds?|lbs?|cloves?|sticks?|litres?|liters?|ml|kg)\b",
    re.IGNORECASE,
)
JOINING = {
    "a", "an", "and", "at", "but", "by", "for", "from", "in", "into", "is", "nor",
    "of", "on", "or", "over", "that", "the", "then", "to", "under", "with",
}  # fmt: skip


def possible(line):
    """A line short enough for a poem that is no list item or contents entry."""
    line = line.strip()
    return bool(
        line
        and len(line) <= LONGEST
        and len(line.split()) <= 13
        and any(c.isalpha() for c in line)
        and not ITEM.search(line)
    )


def headline(line):
    """Capitals throughout, as in a title, a name or an address."""
    words = [w for w in re.findall(r"[^\W\d_][^\s]*", line) if w not in JOINING]
    return all(w[0].isupper() for w in words)


def reads_as_verse(lines, *, set_apart=False):
    """Whether three or more lines read as a poem and not as a list or prose.

    Set apart means that other evidence, such as an inset or several stanzas,
    already separates these lines from the prose around them.
    """
    lines = [line.strip() for line in lines]
    if len(lines) < 3 or not all(map(possible, lines)):
        return False
    # A word divided at the end of a line was broken by a typesetter, not a poet.
    if any(re.search(r"[^\W\d_][-\u00ad\u2010]$", line) for line in lines):
        return False
    size = len(lines)
    words = [len(line.split()) for line in lines]
    mean = sum(words) / size
    if (
        mean < 2.5
        # Clipped sentences, speech, titles and addresses also run short.
        or sum(bool(TERMINAL.search(line)) for line in lines) > 0.6 * size
        or sum(bool(SPOKEN.search(line)) for line in lines) >= 0.4 * size
        or sum(map(headline, lines)) >= 0.6 * size
        or any(c.isdigit() for line in lines for c in line)
        and mean < 5
        # Ingredients of a recipe.
        or sum(bool(MEASURE.search(line)) for line in lines) >= 0.4 * size
    ):
        return False
    open_ends = [not TERMINAL.search(line) for line in lines[:-1]]
    # Where every line starts small, as in a plain list, only a joining word shows
    # that a sentence runs on.
    small = lines[0][:1].islower()
    carried = sum(
        end
        and following[:1].islower()
        and (not small or following.split()[0] in JOINING)
        for end, following in zip(open_ends, lines[1:], strict=True)
    )
    longest = max(map(len, lines))
    # Prose with a break after every printed line fills its measure each time.
    if (
        sum(map(len, lines[:-1])) / (size - 1) >= 36
        and carried >= 0.6 * (size - 1)
        and sum(len(line) >= 0.85 * longest for line in lines[:-1]) >= 0.7 * (size - 1)
    ):
        return False
    paused = sum(bool(RUNNING.search(line)) for line in lines)
    return (
        mean >= 3.5
        and paused + carried >= 2
        or (set_apart and sum(open_ends) >= 0.5 * (size - 1))
    )


def stanzas(groups, *, set_apart=lambda group: False):
    """Pick the groups of lines that form poems, given in reading order.

    Each group holds the lines between two gaps. None marks anything else.
    Return the positions of the groups that belong to a poem.
    """
    found = set()
    start = 0
    for end in range(len(groups) + 1):
        if end < len(groups) and groups[end]:
            continue
        stretch = range(start, end)
        start = end + 1
        # Several stanzas of the same length support each other.
        sizes = [len(groups[i]) for i in stretch]
        regular = (
            len(sizes) >= 3
            and sizes[0] >= 3
            and len(set(sizes[:-1])) == 1
            and sizes[-1] <= sizes[0]
        )
        for i in stretch:
            if reads_as_verse(groups[i], set_apart=regular or set_apart(i)):
                found.add(i)
        # Couplets are too short to judge alone.
        pairs = [i for i in stretch if len(groups[i]) == 2]
        if (
            len(pairs) >= 3
            and len(pairs) >= len(sizes) - 1
            and reads_as_verse([line for i in pairs for line in groups[i]])
        ):
            found.update(pairs)
        # A shorter stanza between or right after confirmed ones belongs to them.
        for i in stretch:
            if (
                i not in found
                and i - 1 in found
                and len(groups[i]) <= 4
                and all(map(possible, groups[i]))
                and not any(map(headline, groups[i]))
                and not any(SPOKEN.search(line.strip()) for line in groups[i])
                and (i + 1 in found or len(groups[i]) > 1)
            ):
                found.add(i)
    return found
