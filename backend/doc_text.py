"""Read the plain text of a binary Word file, independently of Apache POI.

Only the source check uses this. It follows the piece table in the file, so it
knows nothing about styles, and it cannot tell which text is hidden.
"""

import re
from struct import error, unpack_from

END = 0xFFFFFFFA
LIMIT = 200_000_000


class Compound:
    """The few parts of an OLE compound file that hold named streams."""

    def __init__(self, data):
        if data[:8] != b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1" or len(data) > LIMIT:
            raise ValueError("Not a binary Word file")
        self.data = data
        self.size = 1 << unpack_from("<H", data, 30)[0]
        if self.size not in (512, 4096):
            raise ValueError("Unknown sector size")
        start, _, self.cutoff, mini, _, more, count = unpack_from("<7I", data, 48)
        sectors = [s for s in unpack_from("<109I", data, 76) if s < END]
        while more < END and count:
            entries = unpack_from(f"<{self.size // 4}I", data, self.offset(more))
            sectors += [s for s in entries[:-1] if s < END]
            more, count = entries[-1], count - 1
        self.table = [
            value
            for s in sectors
            for value in unpack_from(f"<{self.size // 4}I", data, self.offset(s))
        ]
        folder = self.chain(start)
        self.entries = {}
        root = None
        for at in range(0, len(folder) - 127, 128):
            length = unpack_from("<H", folder, at + 64)[0]
            kind = folder[at + 66]
            if not 2 <= length <= 64 or kind not in (2, 5):
                continue
            name = folder[at : at + length - 2].decode("utf-16-le", "replace")
            entry = unpack_from("<II", folder, at + 116)
            if kind == 5:
                root = entry
            else:
                self.entries.setdefault(name, entry)
        raw = self.chain(mini) if mini < END else b""
        self.small = unpack_from(f"<{len(raw) // 4}I", raw) if raw else ()
        self.pool = self.chain(root[0]) if root and root[0] < END else b""

    def offset(self, sector):
        return (sector + 1) * self.size

    def follow(self, sector, table):
        seen = 0
        while sector < END:
            yield sector
            sector = table[sector]
            seen += 1
            if seen > len(table):
                raise ValueError("Looping sector chain")

    def chain(self, sector):
        return b"".join(
            self.data[self.offset(s) : self.offset(s) + self.size]
            for s in self.follow(sector, self.table)
        )

    def stream(self, name):
        start, length = self.entries[name]
        if length >= self.cutoff:
            return self.chain(start)[:length]
        return b"".join(
            self.pool[s * 64 : s * 64 + 64] for s in self.follow(start, self.small)
        )[:length]


def paragraphs(data):
    """Paragraphs of the main text, footnotes and endnotes, without field codes."""
    try:
        file = Compound(data)
        main = file.stream("WordDocument")
        magic, version = unpack_from("<HH", main, 0)
        flags = unpack_from("<H", main, 10)[0]
        if magic != 0xA5EC or version < 0xC1 or flags & 0x100:
            raise ValueError("Unsupported or encrypted Word file")
        table = file.stream("1Table" if flags & 0x200 else "0Table")
        body, foot, _, _, _, end = unpack_from("<6i", main, 76)
        header = unpack_from("<i", main, 84)[0]
        comments = unpack_from("<i", main, 92)[0]
        start, length = unpack_from("<II", main, 0x1A2)
        text = pieces(main, table[start : start + length])
    except (error, KeyError, IndexError) as exc:
        raise ValueError("Damaged Word file") from exc
    # Headers and comments sit between the footnotes and the endnotes.
    after = body + foot + header + comments
    stories = text[: body + foot], text[after : after + end]
    return [
        part
        for story in stories
        for part in re.split(r"[\r\x07\x0c]", without_codes(story))
        if part.strip()
    ]


def pieces(main, clx):
    at = 0
    while clx[at] == 1:
        at += 3 + unpack_from("<H", clx, at + 1)[0]
    if clx[at] != 2:
        raise ValueError("No piece table")
    size = unpack_from("<I", clx, at + 1)[0]
    at += 5
    count = (size - 4) // 12
    ends = unpack_from(f"<{count + 1}I", clx, at)
    result = []
    for i in range(count):
        place = unpack_from("<I", clx, at + 4 * (count + 1) + 8 * i + 2)[0]
        length = ends[i + 1] - ends[i]
        if place & 0x40000000:
            begin = (place & 0x3FFFFFFF) // 2
            result.append(main[begin : begin + length].decode("cp1252", "replace"))
        else:
            result.append(
                main[place : place + 2 * length].decode("utf-16-le", "replace")
            )
    return "".join(result)


def without_codes(text):
    """Keep what a field shows and drop its instruction."""
    out, stack = [], []
    for c in text:
        if c == "\x13":
            stack.append(True)
        elif c == "\x14" and stack:
            stack[-1] = False
        elif c == "\x15" and stack:
            stack.pop()
        elif not any(stack):
            out.append(c)
    return "".join(out)
