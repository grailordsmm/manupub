"""Link note numbers and symbols that were typed as plain text."""

import re
from collections import defaultdict


def link_runs(book, changes):
    """Split runs at each match and point that part at its note.

    Changes maps the id of a run to its (match, note id) pairs. Return the count.
    """
    if not changes:
        return 0
    for block in book.blocks():
        new = []
        for run in block.runs:
            pos = 0
            for match, target in sorted(
                changes.get(id(run), ()), key=lambda item: item[0].start()
            ):
                if match.start() > pos:
                    new.append(
                        run.model_copy(update={"text": run.text[pos : match.start()]})
                    )
                new.append(run.model_copy(update={"text": match[0], "noteId": target}))
                pos = match.end()
            if not pos:
                new.append(run)
            elif pos < len(run.text):
                new.append(run.model_copy(update={"text": run.text[pos:]}))
        block.runs = new
    book.references()
    return sum(map(len, changes.values()))


def link_typed_notes(book):
    """Link [n] in the text to the one typed note with that number, if unique."""
    notes, references = defaultdict(list), defaultdict(list)
    for block in book.blocks():
        text = "".join(r.text or "" for r in block.runs)
        if (
            block.type == "paragraph"
            and block.wordRole in ("footnotes", "endnotes")
            and (match := re.match(r"\[(\d{1,3})\]\s+\S", text))
        ):
            notes[match[1]].append(block)
            continue
        for run in block.runs:
            if run.text and not (run.href or run.target or run.noteId):
                for match in re.finditer(r"\[(\d{1,3})\]", run.text):
                    references[match[1]].append((run, match))
    changes = defaultdict(list)
    for number, found in notes.items():
        if len(found) == len(references[number]) == 1:
            run, match = references[number][0]
            found[0].type = "note"
            changes[id(run)].append((match, found[0].id))
    return link_runs(book, changes)
