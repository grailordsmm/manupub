"""Generate labeled Word cases before extraction, independently of detector output."""

from random import Random

from docx import Document
from docx.enum.style import WD_STYLE_TYPE
from docx.shared import Pt

MIX = {
    "styled": 15,
    "raw": 15,
    "mixed": 15,
    "nonfiction": 15,
    "memoir": 10,
    "academic": 10,
    "poetry": 5,
    "inconsistent": 10,
    "unconventional": 5,
}
# Separate vocabulary and layout seeds for calibration and the final challenge.
WORDS = {
    "calibration": (
        "Harbour Amber Forest Island Wind Bridge Town Cloud Vale Willow Coast Snow",
        "Alice Rowan",
        "The path to the old village ran through an orchard of flowering trees.",
    ),
    "evaluation": (
        "Orchard Glacier Lake Prairie Garden Moon Desert Mountain River Gate Marsh Valley",
        "Morgan Ellis",
        "Nobody had ever seen the lights so far inland before that winter.",
    ),
}


def cases(split):
    rng = Random(7193 if split == "calibration" else 9281)
    words, author, prose = WORDS[split]
    nouns = words.split()
    for group, count in MIX.items():
        for n in range(count):
            yield manuscript(group, n, nouns, author, prose, rng, split == "evaluation")


def manuscript(group, n, nouns, author, prose, rng, challenge):
    doc = Document()
    doc.core_properties.author = ""
    roles, starts, lines = [], [], []
    title = f"The {rng.choice(nouns)} of {rng.choice(nouns)}"
    size = rng.choice((10, 11, 12, 13))
    doc.styles["Normal"].font.size = Pt(size)
    doc.styles.add_style("Display", WD_STYLE_TYPE.PARAGRAPH).base_style = doc.styles[
        "Heading 1"
    ]
    display_size = size + rng.choice([4, 6, 8])
    chapters = rng.randint(4, 7)
    titles = [f"The {w}" for w in rng.sample(nouns, chapters)]
    mode = {
        "styled": "styled",
        "raw": "raw",
        "mixed": "fingerprint",
        "nonfiction": "contents",
        "memoir": "single",
        "academic": "academic",
        "poetry": "poetry",
        "inconsistent": "varied",
        "unconventional": "display",
    }[group]

    def add(value, role, style="Normal", *, start=False, display=False, page=False):
        if start:
            starts.append(len(roles))
        roles.append(role)
        lines.append(value)
        p = doc.add_paragraph(value, style)
        if page:
            p.paragraph_format.page_break_before = True
        if display:
            p.alignment = 1
            p.paragraph_format.space_before = Pt(16)
            for r in p.runs:
                r.bold = True
                r.font.size = Pt(display_size)
        return p

    raw = group in ("raw", "memoir", "unconventional")
    add(title, "book-title", "Normal" if raw else "Title")
    if n % 3 != 0:
        add(
            "An account of the seasons",
            "subtitle",
            "Normal" if raw else "Subtitle",
        )
        if n % 3 == 2:
            add(
                f"Beyond the {nouns[n % len(nouns)]} there was another world.",
                "tagline",
            )
    add(("By " if n % 2 else "") + author, "author-name")
    if n % 4 == 0:
        add(f"© 2026 {author}", "copyright", page=True)
    if n % 5 == 1:
        add("For my family", "dedication", page=True)
    if mode in ("contents", "single", "academic"):
        add("Contents", "contents-title", page=True)
        for j, name in enumerate(titles):
            leader = "\t" if challenge and j % 2 else " .... "
            add(f"{name}{leader}{3 + j * 7}", "toc-entry")
            if mode == "single" and j == 0:
                add(f"field notes {n} .... 5", "toc-entry")
                if n % 2:
                    add("Background .... 6", "toc-entry")
        if mode == "academic":
            add("descriptive methods .... 46", "toc-entry")
        if n % 4 == 0:
            add("Unpublished supplement .... 82", "toc-entry")

    for j, name in enumerate(titles):
        first = j == 0
        style, display, page = "Normal", False, first
        if mode == "styled":
            style = "Display" if n % 2 else "Heading 1"
            page = n % 3 == 0
        elif mode == "raw":
            name = ["Chapter", "Ch.", "CHAPTER"][n % 3] + f" {j + 1} — {name}"
        elif mode == "fingerprint":
            display = True
            name = name.lower()
            if j < (3 if challenge and n % 2 else 2):
                name = f"Chapter {j + 1}: {name}"
        elif mode in ("contents", "academic"):
            if first or j == chapters - 1:
                style = "Heading 1"
            else:
                name = name.lower()
        elif mode == "single":
            name = name.lower()
        elif mode == "poetry":
            style = "Heading 1"
        elif mode == "varied":
            name = f"Chapter {j + 1 + int(j > 1)}: {name}"
            display = j != 2
            page = True
        elif mode == "display":
            display = True
            name = name.lower()
        heading = add(
            name, "chapter-title", style, start=True, display=display, page=page
        )
        if challenge and mode == "fingerprint" and n % 2 and j == 3:
            heading.runs[0].font.size = Pt(display_size - 1)
        if mode == "poetry":
            add(
                f"The {nouns[j]} bends\nand the stars return\none by one",
                "verse",
            )
            continue
        if mode in ("styled", "raw", "varied") and n % 2:
            add(
                "Under the evening sky",
                "chapter-subtitle",
                "Subtitle" if mode == "styled" else "Normal",
            )
        add(f"“{prose}”" if challenge and j % 2 else prose, "opening-paragraph")
        for k in range(rng.randint(1, 4)):
            add(
                f"We carried the map of the {nouns[j]} with us for another day. "
                * (k + 1),
                "body-paragraph",
            )
        if mode == "academic":
            add("Results", "section-title", "Heading 2")
            add(prose, "opening-paragraph")
            add("Read the tables", "list", "List Bullet")
            if first:
                add("descriptive methods", "section-title")
                add(prose, "opening-paragraph")
        if mode == "contents" and j % 2 == 0:
            doc.add_table(1, 2).cell(0, 0).text = "Inventory"
            roles.append("table")
            lines.append("Inventory")
        if mode in ("styled", "varied", "fingerprint") and j % 2:
            add("Chapter Three", "quote", "Intense Quote" if n % 2 else "Quote")
        if mode == "raw" and j % 2:
            add("***", "scene-break")
            add(prose, "opening-paragraph")
        # Hard negatives: spaces and formatting alone can resemble chapter starts.
        if mode in ("academic", "varied") and j < 3:
            add(f"study {nouns[j].lower()}", "section-title", display=True)
            add(prose, "opening-paragraph")
        if mode == "fingerprint" and n % 4 == 0 and first:
            add("interlude", "section-title", display=True)
            add(prose, "opening-paragraph")
        if mode == "single" and first:
            add(f"field notes {n}", "section-title")
            add(prose, "opening-paragraph")
            if n % 2:
                add("background", "section-title")
                add(prose, "opening-paragraph")
    if n % 2 == 0:
        add("About the Author", "about-the-author", page=True)
        add(f"{author} writes about the changing seasons.", "opening-paragraph")
    return (
        doc,
        {
            "group": group,
            "roles": roles,
            "chapters": starts,
            "lines": lines,
            "title": title,
            "author": author,
        },
    )
