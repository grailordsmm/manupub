"""Write a sample page set for each design and the catalog the Format step lists."""

import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

from docx import Document
from docx.enum.style import WD_STYLE_TYPE

from backend.epub import DESIGNS, GENRES, build, compare, preview_css
from backend.word import extract
from backend.word_structure import prepare
from backend.workers.engine import TEMPLATES, preview

FOLDER = Path("apps/web/public/samples")
CATALOG = Path("apps/web/app/templates.json")
COPYRIGHT = [
    "Copyright © 2026 Clara Wren",
    "All rights reserved.",
    "This is a work of fiction. Names, places and events are imagined.",
    "First edition",
]

# Each genre shows a number, a title and a place or date, which its designs style.
STORIES = {
    "romance": (
        "The Lemon Season",
        "Clara Wren",
        "To anyone who ever missed the last ferry on purpose",
        "June",
        "Naples, early summer",
        [
            "June had planned the whole trip around not falling in love, which was why she had packed three novels and no nice shoes.",
            "The man at the ticket window looked at her list, then at her suitcase. *Only one way?* he asked, and she heard herself say yes.",
            "“You’ll want the left side of the boat,” he said. “That’s where the view is.”",
            "He was right about the view. He was sitting in it.",
        ],
        [
            "By evening the lemons had been carried in from the terrace and nobody had mentioned the ferry home.",
            "June found her list in a pocket and folded it into a very small boat.",
        ],
    ),
    "fantasy": (
        "The Salt Crown",
        "Clara Wren",
        "For those who keep the lamps lit",
        "Isarn",
        "The northern gate, midwinter",
        [
            "Nobody had opened the northern gate in ninety years, so it was a surprise to find footprints on the wrong side of it.",
            "Isarn knelt and laid her palm in the nearest one. The snow was warm. *Still walking*, said the old voice in the stone.",
            "“How many?” called the captain from the wall.",
            "She counted twice before she answered, because the prints went out in pairs and came back alone.",
        ],
        [
            "They lit the seven lamps at dusk. The sixth burned blue, as it had on the night the crown was lost.",
            "Isarn took her father’s sword down from the wall and was sorry to find that it remembered her.",
        ],
    ),
    "science-fiction": (
        "The Quiet Relay",
        "Clara Wren",
        "For the ones still listening",
        "Contact",
        "Relay Nine, Day 412",
        [
            "The signal arrived eleven minutes before it was sent, and Oren logged it that way because the clock had never once been wrong.",
            "It was four seconds long. *Do not answer*, it said, in a voice he knew from the inside of his own helmet.",
            "“Say again, Nine?” The station sounded bored. “You dropped out.”",
            "He looked at the switch under his thumb and at the green light beside it, which was already on.",
        ],
        [
            "Day 413 began with the airlock cycling. Nobody was scheduled to be outside.",
            "Oren counted the suits on the rack, and then the crew, and then the suits again.",
        ],
    ),
    "thriller": (
        "The Ninth Witness",
        "Clara Wren",
        "For my mother, who always guessed the ending",
        "The Landing",
        "Monday, 6:42 a.m.",
        [
            "The phone in the evidence locker rang for the first time in six years, and Detective Hale let it ring twice.",
            "The battery had been taken out in front of her. She had signed for it. *Unknown caller*, said the screen.",
            "“You kept it,” a woman said. “Good. Look at the third photograph.”",
            "Hale knew the file by heart. There had only ever been two.",
        ],
        [
            "By eight the locker was empty, the log was clean and the night clerk had gone home sick.",
            "Hale drove to his address with the radio off. The front door stood open by the width of a hand.",
        ],
    ),
    "fiction": (
        "A House Near Water",
        "Clara Wren",
        "For Ruth, and for the garden",
        "Inheritance",
        "Maine, October 1987",
        [
            "Our mother left the house to all three of us, which was her way of making sure we would have to speak.",
            "My brother came with a tape measure. My sister came with a cake. *Well*, she said to the empty hall, and nobody finished the sentence.",
            "“It’s smaller,” said Tom, though he had not yet measured anything.",
            "The kitchen clock had stopped at ten past four. We each decided, separately, to leave it alone.",
        ],
        [
            "In the morning the lake was so still that the pines seemed to go down as far as they went up.",
            "I made coffee for three in our mother’s dented pot and waited to see who would come down first.",
        ],
    ),
    "horror": (
        "The Quiet Rooms",
        "Clara Wren",
        "For whoever left the hall light on",
        "Room Nine",
        "The Marrow Inn, off season",
        [
            "The inn had eight rooms, and on the third night a woman came down to breakfast and asked who was staying in the ninth.",
            "Nell set out another cup. *Do not look at the stairs*, her aunt had written, and underlined it twice.",
            "“You must have counted wrong,” said Nell.",
            "“I did think so,” the woman said. “Then it knocked back.”",
        ],
        [
            "Nell counted the keys that evening. There were nine hooks, and there had always been nine hooks.",
            "The last key was warm.",
        ],
    ),
    "historical": (
        "The Glass Harbor",
        "Clara Wren",
        "For the women who kept the ledgers",
        "Arrivals",
        "Halifax, December 1917",
        [
            "The ships came in with their lamps covered, and Edith counted them by the sound their ropes made on the pier.",
            "Her father had taught her that. *Listen first*, he used to say, *and look afterward*.",
            "“Eleven,” she told the harbormaster, who had written down ten.",
            "He went to the window and stood there a long while before he reached for his coat.",
        ],
        [
            "The eleventh ship had no name on her bow and no smoke at her funnel.",
            "Edith wrote the hour in the margin of the book, and beneath it, very small, her own initials.",
        ],
    ),
    "young-adult": (
        "Everyone but Marlow",
        "Clara Wren",
        "For anyone who sat by the door",
        "Marlow",
        "Eleven days before",
        [
            "There are four hundred and six people at my school, and on Tuesday morning every one of them forgot my name.",
            "I checked the yearbook. There was a blank where I should have been. *Photo not available*, it said.",
            "“Are you new?” asked my best friend, holding the door.",
            "I had known her since we were five. I said yes, because I wanted to hear what she would tell me.",
        ],
        [
            "By lunch I had been welcomed to the school three times.",
            "The fourth person did not welcome me. He looked up from his tray and turned white.",
        ],
    ),
    "childrens": (
        "Pim and the Borrowed Moon",
        "Clara Wren",
        "For Otto, who asked where it goes",
        "A Very Small Ladder",
        "In which something is missing",
        [
            "On the night the moon went missing, Pim was the only person in Little Wick who was awake to notice.",
            "She had been waiting for a biscuit to cool. *That’s odd*, she thought, for the kitchen had gone quite dark.",
            "“Don’t look at me,” said the cat, who had never spoken before.",
            "Pim put the biscuit in her pocket, in case it was going to be that sort of evening.",
        ],
        [
            "The ladder in the garden was no taller than a teaspoon.",
            "It was, however, extremely well made, and it was leaning against nothing at all.",
        ],
    ),
    "memoir": (
        "What the Kitchen Knew",
        "Clara Wren",
        "For my brothers, who remember it differently",
        "The Yellow Table",
        "Spring 1979",
        [
            "Everything important in my family was said at the yellow table, usually by someone who was looking at the stove.",
            "I learned to read there, upside down, from my mother’s letters. *Do not worry*, they all began.",
            "“Who are you writing to?” I asked her once.",
            "She capped the pen and looked at me as if I had come in from a long way off. “To me,” she said.",
        ],
        [
            "I have the table now. It has been painted twice, and the yellow still comes through.",
            "When I sit down to write, I find that I am looking at the stove.",
        ],
    ),
    "history": (
        "The Salt Road",
        "Clara Wren",
        "To the keepers of small archives",
        "The Price of Salt",
        "The Northern Coast, 1741",
        [
            "In the winter of 1741 a sack of salt cost more than the mule that carried it, and people began to count their mules.",
            "The parish books record the change in a single line. *No cart today*, wrote the clerk, and he wrote it for nineteen days.",
            "“We were not hungry,” a baker told the inquiry that spring. “We were waiting.”",
            "The distinction mattered to the town. It did not matter to the men who had been sent to collect the tax.",
        ],
        [
            "The road itself was nine feet wide and paved for less than half its length.",
            "Along it moved nearly everything the coast would eat, wear or quarrel over for the next hundred years.",
        ],
    ),
    "self-help": (
        "The Unhurried Year",
        "Clara Wren",
        "For everyone with a list",
        "Start With Less",
        "Why smaller plans last longer",
        [
            "Most plans fail in the first week, and they fail for the same reason: they were made by a person who had slept well.",
            "Plan for the other person. *What could I do on my worst day?* is a better question than what you could do on your best.",
            "“I wrote one sentence a day,” a client told me. “It took a year. It was a book.”",
            "She did not find more time. She made the task small enough to fit the time she had.",
        ],
        [
            "Choose one thing. Write down the smallest version of it that would still count.",
            "Then make it smaller. If it feels a little silly, you have probably found the right size.",
        ],
    ),
    "poetry": (
        "Slow Light",
        "Clara Wren",
        "for the early risers",
        "Inventory",
        "after the storm",
        [
            "One boot by the gate, full of rain.",
            "The good chair, facing the wrong way.",
            "Four plums that held on",
            "to a branch that did not.",
        ],
        [
            "I count what is here",
            "until the counting is a kind of thanks,",
            "and the kettle, which has seen worse,",
            "begins its one small song.",
        ],
    ),
}
# What the title page calls the book. The rest are novels.
KINDS = {
    "childrens": "A Story",
    "memoir": "A Memoir",
    "history": "A History",
    "self-help": "A Guide to Doing Less, Well",
    "poetry": "Poems",
}


def story(genre):
    """Four pages: title, copyright, dedication and chapter."""
    title, author, dedication, chapter, place, opening, scene = STORIES[genre]
    text_style = "Verse" if genre == "poetry" else None
    return [
        [
            ("Title", title),
            ("Subtitle", KINDS.get(genre, "A Novel")),
            ("Author", author),
        ],
        [
            ("Copyright", text.replace("Clara Wren", author))
            for text in COPYRIGHT
            if genre not in KINDS or genre == "childrens" or "fiction" not in text
        ],
        [("Dedication", dedication)],
        [
            ("Chapter Number", "1"),
            ("Heading 1", chapter),
            ("Chapter Subtitle", place),
            *((text_style, text) for text in opening),
            ("scene", "* * *"),
            *((text_style, text) for text in scene),
        ],
    ]


def manuscript(path, pages):
    doc = Document()
    for name in (
        "Author",
        "Copyright",
        "Dedication",
        "Chapter Number",
        "Chapter Subtitle",
        "Verse",
    ):
        doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    doc.styles["Subtitle"].font.italic = False
    for number, page in enumerate(pages):
        if number:
            doc.add_page_break()
        for style, text in page:
            named = None if style == "scene" else style
            paragraph = doc.add_paragraph(style=named)
            for i, part in enumerate([text] if style == "scene" else text.split("*")):
                paragraph.add_run(part).italic = True if i % 2 else None
    doc.save(path)


def samples():
    """Render each template through the same steps as a real conversion."""
    with TemporaryDirectory() as folder:
        books = {}
        for genre in GENRES:
            pages = story(genre)
            source = Path(folder) / f"{genre}.docx"
            manuscript(source, pages)
            book = extract(
                source, title=pages[0][0][1], author="Clara Wren", language="en"
            )
            book, _ = prepare(book)
            if len(book.sections) != len(pages):
                raise SystemExit(
                    f"Expected {len(pages)} pages, got {len(book.sections)}"
                )
            books[genre] = book
        result = {}
        for template in TEMPLATES:
            book = books[DESIGNS[template]["genre"]]
            path = Path(folder) / f"{template}.epub"
            build(book, template, path)
            compare(book, path, template)
            with ZipFile(path) as z:
                css = z.read("EPUB/style.css").decode()
            result[template] = preview(path, preview_css(template, css))
        return result


def catalog():
    """Genre names, template names and descriptions for the Format step."""
    return [
        {
            "id": genre,
            "name": name,
            "templates": [
                {k: c[k] for k in ("id", "name", "description")}
                for c in DESIGNS.values()
                if c["genre"] == genre
            ],
        }
        for genre, name in GENRES.items()
    ]


def main():
    FOLDER.mkdir(exist_ok=True)
    CATALOG.write_text(
        json.dumps(catalog(), indent=2, ensure_ascii=False) + "\n",
        encoding="utf8",
        newline="\n",
    )
    for template, html in samples().items():
        (FOLDER / f"{template}.html").write_text(html, encoding="utf8", newline="\n")
        print(FOLDER / f"{template}.html", file=sys.stderr)


if __name__ == "__main__":
    main()
