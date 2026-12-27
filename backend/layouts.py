"""Decide whether a book should keep its pages or let its text flow.

The evidence is how much of each page is picture and how much is text. File
names and metadata are never used. The result is advice, and the author decides.
"""

import re
from dataclasses import dataclass

RECIPE = re.compile(
    r"\b(?:ingredients?|directions|serves|servings|preheat|tbsp|tsp|"
    r"tablespoons?|teaspoons?|cups?|(?:prep|cook)(?:ing)?(?: time)?:?\s+\d+|"
    r"ingredientes|ingrédients|zutaten|ingredienti|ingrediënten)\b",
    re.IGNORECASE,
)
# Below this many words a page is carried by its picture.
FEW = 80
GRID = 24


@dataclass
class Look:
    page: int
    words: int
    # Share of the page covered by pictures.
    picture: float
    recipe: bool = False
    # Confident words recognized inside pictures. None means not examined.
    scanned: int | None = None
    # Read in full, or refused because its text cannot flow. None is unknown.
    refused: bool | None = None


def is_recipe(text):
    return len({m.casefold() for m in RECIPE.findall(text)}) >= 2


def coverage(boxes, width, height):
    """The covered share of a page. Overlapping pictures count once."""
    hit = 0
    for row in range(GRID):
        y = (row + 0.5) * height / GRID
        for col in range(GRID):
            x = (col + 0.5) * width / GRID
            hit += any(l <= x <= r and t <= y <= b for l, t, r, b in boxes)
    return hit / GRID**2


def look(page, geometry):
    boxes = []
    for img in page.bitmap_resources:
        b = img.rect.to_bounding_box().to_top_left_origin(page_height=geometry.heightPt)
        boxes.append((b.l, b.t, b.r, b.b))
    cells = [c.text for c in page.word_cells]
    return Look(
        geometry.number,
        len(cells),
        coverage(boxes, geometry.widthPt, geometry.heightPt),
        is_recipe(" ".join(cells)),
    )


def visual(item):
    """Whether the look of this page matters more than its text. None is unknown."""
    if item.refused:
        return True
    if item.picture < 0.35:
        return False
    if item.words + (item.scanned or 0) >= FEW:
        # Words over a picture need the full reading to tell a scan from a design.
        return None if item.refused is None and item.picture >= 0.6 else False
    if item.scanned is None and item.refused is None and not item.words:
        return None
    return True


def outcome(kind, fixed, pages=0, pictures=0):
    return {"kind": kind, "fixed": fixed, "pages": pages, "picturePages": pictures}


def classify(looks):
    """Choose a layout for a PDF from every page that has content."""
    pages = [p for p in looks if p.words or p.picture]
    if not pages:
        return outcome("text", False)
    known = [v for v in map(visual, pages) if v is not None]
    # Pages that were not read in full are taken to match the ones that were.
    share = sum(known) / len(known) if known else 1
    count = round(share * len(pages))
    illustrated = sum(p.picture >= 0.12 for p in pages)
    recipes = sum(p.recipe for p in pages)
    cookbook = recipes >= max(2, len(pages) * 0.2) and illustrated >= len(pages) * 0.25
    if share < 0.5 and not cookbook:
        return outcome("text", False, len(pages), illustrated)
    words = sum(p.words + (p.scanned or 0) for p in pages) / len(pages)
    kind = (
        "cookbook"
        if cookbook
        else "pictures"
        if words < FEW and illustrated >= len(pages) / 2
        else "designed"
    )
    return outcome(kind, True, len(pages), max(count, illustrated))


def classify_blocks(book):
    """The same question for a Word file, which has no pages to measure."""
    pictures = words = recipes = 0
    for section in book.chapters():
        text = []
        for root in section.blocks:
            for b in root.walk():
                pictures += b.type == "image"
                text += ["".join(r.text or " " for r in b.runs)]
        value = " ".join(text)
        words += len(value.split())
        recipes += is_recipe(value)
    if pictures >= 6 and words / pictures < FEW / 2 and not recipes:
        return outcome("pictures", True, pictures=pictures)
    if recipes >= 2 and pictures >= 3 and pictures >= recipes / 2:
        return outcome("cookbook", True, pictures=pictures)
    return outcome("text", False, pictures=pictures)


NAMES = {
    "pictures": "a picture book or comic",
    "cookbook": "an illustrated cookbook",
    "designed": "a designed book, such as a magazine or textbook",
}


def explain(layout, available):
    """Say what was found and what it means, in the author's terms."""
    if not layout["fixed"]:
        return None
    name = NAMES[layout["kind"]]
    if available:
        return (
            f"This looks like {name}. Keeping the page layout holds "
            "pictures and text together."
        )
    return (
        f"This looks like {name}. Images "
        "may move as the text adjusts. To keep the layout, export a PDF and upload it."
    )


def declared_fixed(data, root):
    """Whether an EPUB says that its pages are fixed, in any common dialect."""
    if root.xpath(
        '//*[@property="rendition:layout" and normalize-space(text())="pre-paginated"]'
    ):
        return True
    if root.xpath(
        '//*[local-name()="meta" and @name="fixed-layout" and @content="true"]'
    ):
        return True
    items = root.xpath('//*[local-name()="itemref"]')
    fixed = [
        i
        for i in items
        if "rendition:layout-pre-paginated" in (i.get("properties") or "").split()
    ]
    if items and len(fixed) * 2 > len(items):
        return True
    options = data.get("META-INF/com.apple.ibooks.display-options.xml", b"")
    return bool(
        re.search(
            rb"""name=["']fixed-layout["'][^>]*>\s*true\s*<""", options, re.IGNORECASE
        )
    )
