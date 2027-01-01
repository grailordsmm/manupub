"""The web reader opening finished EPUB files inside its opaque frame."""

import base64
import io
import os
import wave
from pathlib import Path
from zipfile import ZipFile

import pytest

from tests.test_advanced_fixed import illustrated, make  # noqa: F401

PUBLIC = Path("apps/web/public")
pytestmark = pytest.mark.skipif(
    not os.getenv("CHROMIUM_PATH") or not (PUBLIC / "reader.js").is_file(),
    reason="Requires Chromium and a built web reader",
)
HOST = """<!DOCTYPE html><body style="margin:0"><script>
window.secret = "kept"; window.seen = []; window.last = {};
onmessage = e => { if (e.source === frames[0]) {
  seen.push(e.data); Object.assign(last, e.data); } };
window.send = m => frames[0].postMessage(m, "*");
window.openBook = (data, facing) => send({start: 0, facing, epub: new Blob(
  [Uint8Array.from(atob(data), c => c.charCodeAt(0))])});
</script><button onclick="send({narrate: !last.narrating})" style="position:absolute;right:0;z-index:1">Read</button><iframe allow="autoplay" sandbox="allow-scripts" src="/reader.html"
style="border:0;width:900px;height:600px"></iframe>"""
CONTAINER = """<container version="1.0" xmlns="urn:oasis:names:tc:opendocument:xmlns:container">
<rootfiles><rootfile full-path="O/p.opf" media-type="application/oebps-package+xml"/></rootfiles></container>"""
PIXEL = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNk+M9QDwADhgGAWjR9awAAAABJRU5ErkJggg=="
)


@pytest.fixture(params=["chromium", "firefox", "webkit"])
def reader(request):
    from playwright.sync_api import sync_playwright

    with sync_playwright() as pw:
        engine = getattr(pw, request.param)
        if request.param == "chromium":
            browser = engine.launch(
                executable_path=os.environ["CHROMIUM_PATH"],
                args=["--autoplay-policy=document-user-activation-required"],
            )
        elif Path(engine.executable_path).exists():
            browser = engine.launch()
        else:
            pytest.skip(request.param + " is not installed")
        page = browser.new_page(viewport={"width": 900, "height": 600})
        page.requested = []

        def serve(route):
            url = route.request.url
            page.requested.append(url)
            name = url.split("/")[-1].split("?")[0]
            if url == "https://reader.test/":
                route.fulfill(body=HOST, content_type="text/html")
            elif url.startswith("https://reader.test/") and (PUBLIC / name).is_file():
                route.fulfill(path=PUBLIC / name)
            else:
                route.abort()

        page.route("**/*", serve)
        page.goto("https://reader.test/", wait_until="load")
        yield page
        browser.close()


def show(page, path, facing=False):
    data = base64.b64encode(path.read_bytes()).decode()
    page.evaluate("([d, f]) => openBook(d, f)", [data, facing])
    page.wait_for_function("last.pages || last.failed")
    assert not page.evaluate("last.failed")


def sheets(page):
    """The open fixed pages. An empty half of a spread has no content."""
    return [f for f in page.frames if f.url == "about:srcdoc"]


def turned(page, action, opened):
    action()
    page.wait_for_function("o => last.open?.join() === o", arg=opened)


def package(path, pages, css="", head="", fixed=False, spoken=False):
    items = "".join(
        f'<item id="p{i}" href="p{i}.xhtml" media-type="application/xhtml+xml"'
        + f' media-overlay="s{i}"/><item id="s{i}" href="s{i}.smil"' * spoken
        + ' media-type="application/smil+xml"' * spoken
        + "/>"
        for i in range(len(pages))
    )
    layout = '<meta property="rendition:layout">pre-paginated</meta>' * fixed
    layout += '<meta property="media:active-class">now</meta>' * spoken
    with ZipFile(path, "w") as z:
        z.writestr("mimetype", "application/epub+zip")
        z.writestr("META-INF/container.xml", CONTAINER)
        z.writestr(
            "O/p.opf",
            f"""<package xmlns="http://www.idpf.org/2007/opf" version="3.0" unique-identifier="i">
<metadata xmlns:dc="http://purl.org/dc/elements/1.1/"><dc:identifier id="i">x</dc:identifier>
<dc:title>T</dc:title><dc:language>en</dc:language>{layout}</metadata><manifest>{items}
<item id="n" href="nav.xhtml" media-type="application/xhtml+xml" properties="nav"/>
<item id="c" href="s.css" media-type="text/css"/><item id="d" href="more.css" media-type="text/css"/>
<item id="g" href="i.png" media-type="image/png"/><item id="a" href="a.wav" media-type="audio/wav"/></manifest><spine>"""
            + "".join(f'<itemref idref="p{i}"/>' for i in range(len(pages)))
            + "</spine></package>",
        )
        z.writestr(
            "O/nav.xhtml",
            """<html xmlns="http://www.w3.org/1999/xhtml" xmlns:epub="http://www.idpf.org/2007/ops"><body>
<nav epub:type="toc"><ol><li><a href="p0.xhtml">First</a></li></ol></nav></body></html>""",
        )
        z.writestr("O/s.css", '@import "more.css";' + css)
        z.writestr("O/more.css", ".imported{color:rgb(1,2,3)}")
        z.writestr("O/i.png", PIXEL)
        if spoken:
            sound = io.BytesIO()
            with wave.open(sound, "wb") as w:
                w.setparams((1, 2, 8000, 0, "NONE", ""))
                w.writeframes(bytes(2 * 8000 * 3))
            z.writestr("O/a.wav", sound.getvalue())
            for i in range(len(pages)):
                z.writestr(
                    f"O/s{i}.smil",
                    '<smil xmlns="http://www.w3.org/ns/SMIL" version="3.0"><body>'
                    + "".join(
                        f'<par><text src="p{i}.xhtml#{n}"/><audio src="a.wav" '
                        f'clipBegin="{t}s" clipEnd="{t + 1.5}s"/></par>'
                        for n, t in (("one", 0), ("two", 1.5))
                    )
                    + "</body></smil>",
                )
        for i, body in enumerate(pages):
            z.writestr(
                f"O/p{i}.xhtml",
                f"""<html xmlns="http://www.w3.org/1999/xhtml"><head><title>t</title>
<link rel="stylesheet" href="s.css"/>{head}</head>{body}</html>""",
            )
    return path


ATTACK = """<script>parent.parent.postMessage({pwned:1},'*')</script>
<img src="i.png" alt="own" onload="parent.postMessage({pwned:1},'*')"/>
<img src="https://evil.test/track.png" alt=""/>
<iframe src="https://evil.test/frame"></iframe>
<form action="https://evil.test/form"><input name="a"/><button id="go">Go</button></form>
<a id="out" href="https://evil.test/away">Leave</a>
<a id="js" href="javascript:parent.postMessage({pwned:1},'*')">Run</a>
<a id="in" href="p1.xhtml#spot">Inside</a>"""
META = '<meta http-equiv="refresh" content="0;url=https://evil.test/refresh"/>'


def test_flowing_epub_uses_its_own_styles(reader, tmp_path):
    css = """html{font-size:62.5%} body{font-size:2rem;color:rgb(9,8,7)}
body > p.big{font-size:3rem;background:url(https://evil.test/css.png)}
.page,div{margin-left:77px}"""
    pages = [
        f'<body class="b"><p class="big">Opening</p><p class="imported">More</p>{ATTACK}</body>',
        "<body><h1>Second</h1>"
        + "<p>Filler text.</p>" * 200
        + '<p id="spot">Spot</p></body>',
    ]
    show(reader, package(tmp_path / "b.epub", pages, css, META))
    assert reader.evaluate("last.labels") == ["First", "Second"]
    frame = reader.frames[1]
    style = "(n, p) => getComputedStyle(n)[p]"
    assert frame.locator(".big").evaluate(style, "fontSize") == "30px"
    assert frame.locator("book-body").evaluate(style, "color") == "rgb(9, 8, 7)"
    assert frame.locator(".imported").evaluate(style, "color") == "rgb(1, 2, 3)"
    assert frame.locator("book-page").evaluate(style, "marginLeft") == "0px"
    assert frame.locator("img[alt=own]").evaluate("n => n.naturalWidth") == 1
    assert frame.locator("script, iframe", has_text="pwned").count() == 0
    for name in ("go", "out", "js"):
        frame.locator("#" + name).evaluate("n => n.click()")
    reader.wait_for_timeout(300)
    assert reader.frames[1].url == "https://reader.test/reader.html"
    assert reader.evaluate("last.index") == 0
    # A link opens the page that holds its target.
    frame.locator("#in").evaluate("n => n.click()")
    reader.wait_for_function("last.index === 1 && last.page > 0")
    box = frame.locator("#spot").bounding_box()
    assert 0 <= box["x"] < 900
    assert not reader.evaluate("seen.some(m => m.pwned)")
    assert not [u for u in reader.requested if "evil.test" in u]
    assert (
        frame.evaluate(
            "(() => { try { return parent.secret } catch { return 'blocked' } })()"
        )
        == "blocked"
    )


def test_fixed_epub_is_sealed(reader, tmp_path):
    head = '<meta name="viewport" content="width=400, height=600"/>' + META
    pages = [f"<body>{ATTACK}</body>", '<body><p id="spot">Two</p></body>']
    css = "body{margin:0;background:url(https://evil.test/css.png)}"
    show(reader, package(tmp_path / "f.epub", pages, css, head, fixed=True))
    assert reader.evaluate("last.sheet") == {"width": 400, "height": 600}
    [page] = sheets(reader)
    assert page.locator("img[alt=own]").evaluate("n => n.naturalWidth") == 1
    for name in ("go", "out", "js"):
        page.locator("#" + name).evaluate("n => n.click()")
    reader.wait_for_timeout(300)
    assert reader.evaluate("last.index") == 0
    assert sheets(reader) == [page]
    assert (
        page.evaluate(
            "(() => { try { return parent.document.body.innerHTML } catch { return 'blocked' } })()"
        )
        == "blocked"
    )
    page.locator("#in").evaluate("n => n.click()")
    reader.wait_for_function("last.index === 1")
    assert not reader.evaluate("seen.some(m => m.pwned)")
    assert not [u for u in reader.requested if "evil.test" in u]


def test_facing_pages_and_panels(reader, illustrated):  # noqa: F811
    path, _, _ = make(illustrated, spread="ltr")
    show(reader, path, facing=True)
    assert reader.evaluate("last.labels") == [
        "The Café",
        "Four frames",
        "Page 3",
        "Page 4",
    ]
    assert reader.evaluate("last.open") == [0]
    single = reader.evaluate("last.sheet.width")
    [cover] = sheets(reader)
    assert cover.locator("text").text_content() == "The Café"
    cover.wait_for_function("[...document.fonts].some(f => f.status === 'loaded')")
    turned(reader, lambda: reader.evaluate("send({turn: 1})"), "1,2")
    assert reader.evaluate("last.sheet.width") == 2 * single
    left, right = [f.frame_element().bounding_box() for f in sheets(reader)]
    assert left["x"] + left["width"] <= right["x"] + 1
    comic = sheets(reader)[0]
    before = comic.locator("svg").bounding_box()["width"]
    comic.locator(".panel").first.click()
    assert comic.locator("svg").bounding_box()["width"] > 1.5 * before
    assert reader.evaluate("last.open") == [1, 2]
    comic.locator(".return:visible").click()
    assert comic.locator("svg").bounding_box()["width"] == before
    # A narrow screen shows one page at a time without losing the place.
    turned(reader, lambda: reader.evaluate("send({facing: false})"), "1")
    turned(reader, lambda: reader.evaluate("send({turn: 1})"), "2")
    turned(reader, lambda: reader.evaluate("send({turn: -1})"), "1")
    turned(reader, lambda: reader.evaluate("send({index: 3})"), "3")
    turned(reader, lambda: reader.evaluate("send({turn: 1})"), "3")


def test_right_to_left_pages(reader, illustrated):  # noqa: F811
    path, _, _ = make(illustrated, spread="rtl")
    show(reader, path)
    assert reader.evaluate("last.rtl") is True
    for page in "0123":
        assert reader.evaluate("last.open.join()") == page
        if page < "3":
            # The left edge leads on.
            turned(reader, lambda: reader.mouse.click(260, 590), str(int(page) + 1))
    # The next page of a spread is on the left.
    reader.evaluate("send({facing: true})")
    turned(reader, lambda: reader.evaluate("send({index: 1})"), "1,2")
    second, first = sorted(
        sheets(reader), key=lambda f: f.frame_element().bounding_box()["x"]
    )
    assert first.locator(".panel").count() == 4
    assert second.locator(".panel").count() == 0


@pytest.mark.parametrize("fixed", [False, True])
def test_read_aloud(reader, tmp_path, fixed):
    filler = "" if fixed else "<p>Filler text.</p>" * 120
    pages = [f'<body><p id="one">One</p>{filler}<p id="two">Two</p></body>'] * 2
    head = '<meta name="viewport" content="width=400, height=600"/>' * fixed
    css = ".now{color:rgb(200,0,0)}"
    path = package(tmp_path / "n.epub", pages, css, head, fixed, spoken=True)
    show(reader, path)
    assert reader.evaluate("last.narrated") is True

    def now(name):
        frame = sheets(reader)[0] if fixed else reader.frames[1]
        expect = frame.locator(f"#{name}.now")
        expect.wait_for(state="attached", timeout=8000)
        assert frame.locator(".now").count() == 1
        assert expect.evaluate("n => getComputedStyle(n).color") == "rgb(200, 0, 0)"

    read = reader.get_by_role("button", name="Read")
    read.click()
    now("one")
    now("two")
    # The open page follows the voice, in this section and into the next.
    assert fixed or reader.evaluate("last.page") > 0
    reader.wait_for_function("last.index === 1", timeout=8000)
    now("one")
    read.click()
    reader.wait_for_function("last.narrating === false")
    reader.wait_for_timeout(2000)
    now("one")
    read.click()
    now("two")
    # It ends with the book.
    reader.wait_for_function("last.narrating === false", timeout=8000)
    # Turning a page stops it.
    reader.evaluate("send({index: 0})")
    reader.wait_for_function("last.index === 0")
    read.click()
    now("one")
    reader.evaluate("send({index: 1})")
    reader.wait_for_function("last.index === 1 && last.narrating === false")
    reader.wait_for_timeout(2000)
    assert reader.evaluate("last.index === 1 && !last.narrating")
