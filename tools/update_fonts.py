"""Fetch the Google Fonts families that templates use and Configure offers, with their licenses.

Run python tools/update_fonts.py after editing FAMILIES. Google serves complete
static TrueType files to clients that name no browser. Conversion never downloads.
"""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from urllib.parse import quote_plus
from urllib.request import Request, urlopen

from fontTools.ttLib import TTFont

FOLDER = Path(__file__).parents[1] / "backend" / "fonts"
WEB = Path(__file__).parents[1] / "apps" / "web" / "app" / "fonts.json"
FULL = ("0,400", "0,700", "1,400", "1,700")
UPRIGHT = ("0,400", "0,700")
ONE = ("0,400",)
# Only a family with real bold and italic faces can set body text.
FAMILIES = [
    *(
        (name, "serif", FULL)
        for name in (
            "Alegreya",
            "Bitter",
            "Cormorant Garamond",
            "Crimson Text",
            "EB Garamond",
            "Gelasio",
            "Libre Baskerville",
            "Literata",
            "Lora",
            "Merriweather",
            "Playfair Display",
            "Source Serif 4",
        )
    ),
    *(
        (name, "sans-serif", FULL)
        for name in (
            "Cabin",
            "DM Sans",
            "Figtree",
            "Josefin Sans",
            "Jost",
            "Lato",
            "Montserrat",
            "Nunito Sans",
            "Open Sans",
            "Raleway",
            "Roboto Condensed",
            "Source Sans 3",
        )
    ),
    ("Abril Fatface", "display", ONE),
    ("Anton", "display", ONE),
    ("Bebas Neue", "display", ONE),
    ("Bodoni Moda", "display", UPRIGHT),
    ("Bungee", "display", ONE),
    ("Cinzel", "display", UPRIGHT),
    ("DM Serif Display", "display", ONE),
    ("Limelight", "display", ONE),
    ("Oswald", "display", UPRIGHT),
    ("Righteous", "display", ONE),
    ("Unbounded", "display", UPRIGHT),
    ("Yeseva One", "display", ONE),
    ("Alex Brush", "script", ONE),
    ("Allura", "script", ONE),
    ("Caveat", "script", UPRIGHT),
    ("Cookie", "script", ONE),
    ("Dancing Script", "script", UPRIGHT),
    ("Great Vibes", "script", ONE),
    ("Kaushan Script", "script", ONE),
    ("Marck Script", "script", ONE),
    ("Pacifico", "script", ONE),
    ("Parisienne", "script", ONE),
    ("Pinyon Script", "script", ONE),
    ("Sacramento", "script", ONE),
]


def fetch(url):
    request = Request(url, headers={"User-Agent": "curl/8"})
    with urlopen(request, timeout=60) as reply:
        return reply.read()


def suffix(weight, italic):
    return "-bold" * (weight == 700) + "-italic" * italic


def family(entry):
    name, kind, faces = entry
    ident = name.lower().replace(" ", "-")
    axes = "ital,wght@" + ";".join(faces)
    if faces != FULL:
        axes = "wght@" + ";".join(f[2:] for f in faces)
    address = "https://fonts.googleapis.com/css2?family="
    rules = fetch(address + quote_plus(name) + ":" + axes).decode()
    found = re.findall(
        r"font-style: (\w+);\s*font-weight: (\d+);\s*(?:font-stretch: \w+;\s*)?src: url\((https://fonts\.gstatic\.com/[^)]+\.ttf)\)",
        rules,
    )
    if len(found) != len(faces):
        raise SystemExit(f"Expected {len(faces)} faces for {name}, got {len(found)}")
    folder = FOLDER / ident
    folder.mkdir(parents=True, exist_ok=True)
    digests = {}
    for style, weight, url in sorted(found):
        data = fetch(url)
        font = TTFont(BytesIO(data))
        if font["OS/2"].fsType or "fvar" in font:
            raise SystemExit(f"{name} is restricted or variable")
        file = ident + suffix(int(weight), style == "italic") + ".ttf"
        (folder / file).write_bytes(data)
        digests[file] = sha256(data).hexdigest()
    source = "https://raw.githubusercontent.com/google/fonts/main/ofl/"
    text = fetch(source + ident.replace("-", "") + "/OFL.txt")
    if b"SIL OPEN FONT LICENSE Version 1.1" not in text:
        raise SystemExit(f"Review the license of {name}")
    (folder / "OFL.txt").write_bytes(text)
    return {
        "id": ident,
        "name": name,
        "kind": kind,
        "body": faces == FULL,
        "files": dict(sorted(digests.items())),
    }


def save(path, value):
    path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf8", newline="\n")


def main():
    with ThreadPoolExecutor(8) as pool:
        found = list(pool.map(family, FAMILIES))
    save(FOLDER / "catalog.json", found)
    save(WEB, [{k: f[k] for k in ("id", "name", "kind", "body")} for f in found])


if __name__ == "__main__":
    main()
