"""Real browser checks using synthetic books, disposable Redis, HTTPS and RQ."""

import base64
import json
import os
import re
import time
from hashlib import sha256
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

from docx import Document
from PIL import Image
from playwright.sync_api import Error as BrowserError
from playwright.sync_api import expect, sync_playwright
from pypdf import PdfWriter
from redis import Redis

from .pdf_samples import canvas
from .qualify_jobs import service


def main():
    folder = Path("out/web-qualification")
    folder.mkdir(parents=True, exist_ok=True)
    source = folder / "Harbour.docx"
    doc = Document()
    doc.core_properties.title = "The Harbour"
    doc.core_properties.author = "Lee Park"
    for number, text in [(1, "The tide turned."), (2, "A bell rang out.")]:
        doc.add_heading(f"Chapter {number}", level=1)
        doc.add_paragraph(text)
        for line in range(1, 26):
            doc.add_paragraph(f"Wave {line} rolled past the harbour wall. " * 6)
    doc.save(source)
    with service(web=True) as (origin, _, _, root, url), sync_playwright() as pw:
        browser = pw.chromium.launch(executable_path=os.getenv("CHROMIUM_PATH"))
        page = browser.new_page(ignore_https_errors=True)
        page.set_default_timeout(12000)
        errors = []
        reports = []

        def record(response):
            if "/api/download/" in response.url and response.url.endswith(
                "?kind=report"
            ):
                reports.append(response)

        page.on("response", record)
        page.on("pageerror", lambda e: errors.append(str(e)))
        page.on("console", lambda m: print(m.text[:160]) if m.type == "error" else None)

        def button(name):
            return page.get_by_role("button", name=name, exact=True)

        def shot(name):
            page.evaluate("document.fonts.ready")
            for width, height in [(390, 844), (1440, 900)]:
                page.set_viewport_size({"width": width, "height": height})
                page.evaluate("window.scrollTo(0,0)")
                assert page.evaluate(
                    "document.documentElement.scrollWidth <= innerWidth"
                ), name
                page.screenshot(path=str(folder / f"{name}-{width}.png"))

        page.route(
            "**/api/capabilities", lambda r: r.fulfill(status=503, body="Offline")
        )
        for _ in range(50):
            try:
                page.goto(origin)
                break
            except BrowserError:
                time.sleep(0.1)
        try:
            expect(page.locator("main [role=alert]")).to_contain_text("connect")
            page.unroute("**/api/capabilities")
            button("Try Again").click()
            expect(button("Select File")).to_be_enabled()
            expect(page.locator("main [role=alert]")).to_be_empty()
            expect(page.locator("header")).to_have_css("border-bottom-width", "1px")
            expect(page.locator("header nav, link[rel~=icon]")).to_have_count(0)
            marks = page.locator('img[src="/bookhiiv.svg"]')
            expect(marks).to_have_count(1)
            footer = page.get_by_role("contentinfo")
            expect(footer.locator("img")).to_have_count(0)
            expect(footer).not_to_contain_text("BookHiiv")
            expect(footer.get_by_role("heading")).to_have_count(4)
            for link in footer.get_by_role("link").all():
                target = link.get_attribute("href")
                if target.startswith("/"):
                    assert page.request.get(origin + target).status == 200
                    continue
                assert target.startswith("#")
                expect(page.locator(target)).to_have_count(1)
            footer.get_by_role("link", name="File retention").click()
            retention = button("How Long Do You Keep My Files?")
            expect(retention).to_have_attribute("aria-expanded", "true")
            expect(retention).to_be_focused()
            retention.click()
            footer.get_by_role("link", name="Back to top").click()
            page.wait_for_function("window.scrollY === 0")
            expect(page.locator("h1")).to_be_in_viewport()
            assert page.request.get(origin + "/favicon.ico").status == 204
            shot("landing")
            expect(page.locator(".showcase")).to_have_css(
                "background-color", "rgb(246, 247, 248)"
            )
            assert (
                "Opening preview"
                not in page.request.get(origin + "/reader.html").text()
            )
            expect(button("Select File")).to_have_css(
                "background-color", "rgb(23, 23, 23)"
            )
            expect(page.locator(".hero .formats")).to_be_visible()
            expect(page.locator(".drop")).to_contain_text("50 MB")
            expect(page.locator(".drop")).to_contain_text(
                "Files are kept only for processing and deleted immediately afterwards."
            )
            expect(page.locator("h1")).to_have_text(
                "Turn Your Manuscript Into an eBook"
            )
            expect(
                page.get_by_role("button", name="Will My Pages Look the Same?")
            ).to_be_visible()
            expect(page.locator(".features article")).to_have_count(3)
            for heading in page.locator(".features h3").all():
                expect(heading).to_have_css("font-size", "16px")
            for removed in ("Privacy", "Terms"):
                expect(page.get_by_text(removed, exact=True)).to_have_count(0)
            expect(page.locator(".providers")).to_have_count(0)
            logos = page.get_by_role("list", name="EPUB publishing platforms")
            expect(logos.get_by_role("link")).to_have_count(0)
            expect(logos.get_by_role("img")).to_have_count(4)
            for logo in logos.locator("img").all():
                expect(logo).to_have_attribute("src", re.compile("^/publishing/"))
                assert logo.evaluate(
                    "img => img.decode().then(() => img.naturalWidth > 0)"
                )

            reviews = page.get_by_role("region", name="Sample Author Reviews")
            expect(reviews.get_by_role("button")).to_have_count(0)
            expect(reviews).not_to_contain_text("Sample review")
            reviews.focus()
            current = reviews.get_by_role("figure")
            expect(current).to_have_count(1)
            expect(current.get_by_role("img", name="5 out of 5 stars")).to_be_visible()
            quote = current.locator("blockquote")
            first = quote.inner_text()
            reviews.press("ArrowLeft")
            expect(quote).not_to_have_text(first)
            reviews.press("ArrowRight")
            expect(quote).to_have_text(first)

            for ext in ("idml", "indd"):
                expect(page.locator("main")).not_to_contain_text(ext.upper())
                page.locator("#browse").set_input_files(
                    {
                        "name": f"bad.{ext}",
                        "mimeType": "application/octet-stream",
                        "buffer": b"bad",
                    }
                )
                expect(page.locator("main [role=alert]")).to_contain_text(
                    "Choose a supported file type"
                )
                button("Dismiss Message").click()
                expect(page.locator("main [role=alert]")).to_be_empty()
                expect(button("Select File")).to_be_focused()
            button("Select File").focus()
            with page.expect_file_chooser() as chooser:
                page.keyboard.press("Enter")
            chooser.value.set_files(source)
            expect(page.locator(".process h1")).to_contain_text("Your File")
            expect(footer).to_have_count(0)
            expect(marks).to_have_count(0)
            expect(page.locator("main [role=alert]")).to_be_empty()
            # A Word file has nothing to decide, so reading starts by itself.
            expect(button("Review Details")).to_have_count(0)
            shot("analyzing")
            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=20000
            )
            expect(page.locator("ol[aria-label='Conversion steps'] li")).to_have_count(
                5
            )
            expect(page.locator("[role=radio][value=apply_template]")).to_be_checked()
            expect(page.locator("[role=radio][value=preserve_layout]")).to_be_disabled()
            expect(page.get_by_text("Suggested", exact=True)).to_have_count(0)
            # The preview shows this book, and switching designs keeps the page.
            sample = page.frame_locator("iframe").locator("body")
            for width, height in [(390, 844), (1440, 900), (1440, 700)]:
                page.set_viewport_size({"width": width, "height": height})
                box = page.locator("iframe").bounding_box()
                assert abs(box["width"] / box["height"] - 3 / 4) < 0.01, box
            page.set_viewport_size({"width": 1440, "height": 900})
            expect(page.get_by_text("Files expire")).to_have_count(0)
            expect(button("Start Over")).to_be_visible()
            expect(page.get_by_text("Live Book Preview", exact=True)).to_be_visible()
            toolbar = page.get_by_role("group", name="Preview controls")
            expect(toolbar).to_be_visible()
            expect(toolbar.locator(".font-mono").first).to_have_css(
                "font-family", re.compile("GeistMono", re.IGNORECASE)
            )
            pages = page.get_by_label("Table of contents")
            expect(pages.locator("option")).to_have_text(["Chapter 1", "Chapter 2"])
            expect(sample).to_contain_text("The tide turned.")
            heading = sample.locator("h1")
            expect(heading).to_have_css("text-align", "center")
            pages.select_option("Chapter 2")
            expect(sample).to_contain_text("A bell rang out.")
            requests = []
            page.on("request", lambda r: requests.append(r.url))
            page.locator("[role=radio][value=fiction-side-a]").check()
            expect(heading).to_have_css("text-align", "left")
            expect(sample).to_contain_text("A bell rang out.")
            expect(pages).to_have_value("1")
            page.locator("[role=radio][value=fiction-margin]").check()
            expect(heading).to_have_css("text-align", "right")
            page.locator("[role=radio][value=fiction-side-a]").check()
            expect(heading).to_have_css("text-align", "left")
            # A design changes at once and asks only for its fonts.
            assert all("/api/fonts/" in url for url in requests), requests
            shot("format")
            button("Review Details").click()
            page.locator("input[name=title]").fill("The Harbour at Dawn")
            button("Back to Format").click()
            expect(page.locator("[role=radio][value=fiction-side-a]")).to_be_checked()
            button("Review Details").click()
            expect(page.locator("input[name=title]")).to_have_value(
                "The Harbour at Dawn"
            )
            live = page.frame_locator("iframe").locator("body")
            roles = (
                page.locator("summary").filter(has_text="Review paragraph roles").first
            )
            roles.click()
            compare = page.locator("summary").filter(
                has_text="Compare your file with the eBook"
            )
            compare.click()
            row = page.get_by_role("row").filter(has_text="Chapter 1").first
            expect(row).to_contain_text("Heading 1", ignore_case=True)
            expect(row).to_contain_text("chapter title")
            shot("compare")
            compare.click()
            search = page.get_by_label("Search paragraphs")
            search.fill("The tide turned.")
            role = page.get_by_label("Role for The tide turned.", exact=True)
            role.select_option("quote")
            expect(roles).to_contain_text("1 changes")
            role.select_option("")
            roles.click()
            expect(page.locator("#titlePage")).not_to_be_checked()
            expect(live).to_contain_text("The tide turned.")
            expect(live).not_to_contain_text("The Harbour at Dawn")
            page.locator("#titlePage").click()
            expect(live).to_contain_text("The Harbour at Dawn")
            expect(page.locator(".pages").get_by_role("switch")).to_have_count(6)
            copyright_switch = page.get_by_role("switch", name="Copyright")
            page.locator("#copyrightLabel").click()
            expect(copyright_switch).not_to_be_checked()
            page.locator("#copyrightLabel").locator("..").click()
            expect(copyright_switch).not_to_be_checked()
            copyright_switch.click()
            expect(live).to_contain_text("All rights reserved.")
            notice = page.locator("#copyrightText")
            toolbar = page.get_by_role("group", name="Copyright editor")
            expect(toolbar.get_by_role("button")).to_have_count(13)
            for label in (
                "Bold",
                "Italic",
                "Underline",
                "Bulleted List",
                "Numbered List",
                "Block Quote",
                "Insert Divider",
                "Align Left",
                "Center",
                "Align Right",
                "Insert Link",
                "Undo",
                "Redo",
            ):
                expect(
                    toolbar.get_by_role("button", name=label, exact=True)
                ).to_be_visible()
            notice.fill("Custom notice by Lee Park")
            notice.press("ControlOrMeta+a")
            button("Bold").click()
            page.mouse.move(0, 0)  # Check the pressed colour without hover.
            expect(notice.locator("strong")).to_have_text("Custom notice by Lee Park")
            expect(button("Bold")).to_have_css("background-color", "rgb(23, 23, 23)")
            button("Center").click()
            button("Insert Link").click()
            expect(button("Apply Link")).to_have_css(
                "background-color", "rgb(23, 23, 23)"
            )
            page.get_by_label("Link Address").fill("https://example.org/")
            button("Apply Link").click()
            expect(live.locator("strong")).to_contain_text("Custom notice by Lee Park")
            button("Insert Divider").click()
            page.keyboard.type("First item")
            button("Numbered List").click()
            notice.press("Enter")
            page.keyboard.type("Next item")
            expect(live.locator("ol li")).to_have_count(2)
            expect(live.locator("hr")).to_have_count(1)
            page.locator("#copyrightPage").click()
            for key in ("dedication", "preface", "acknowledgments", "about-the-author"):
                toggle = page.locator(f"#{key}Page")
                field = page.locator(f"#{key}Text")
                toggle.click()
                if key == "dedication":
                    button("Convert to EPUB").click()
                    expect(field).to_be_focused()
                    expect(page.locator(f"#{key}TextError")).to_have_text(
                        "Enter text or turn off this section."
                    )
                field.fill(f"Sample {key} & more.")
                expect(live).to_contain_text(f"Sample {key} & more.")
                toggle.press("Space")
                expect(field).to_have_count(0)
                expect(live).not_to_contain_text(f"Sample {key} & more.")
            page.locator("#copyrightPage").click()
            expect(notice.locator("strong")).to_have_text("Custom notice by Lee Park")
            expect(notice.locator("hr")).to_have_count(1)
            page.locator("#copyrightPage").click()
            # The way forward stays in view however long the step is.
            for part in (0, 0.5, 1):
                page.evaluate(
                    "f => scrollTo(0, f * document.documentElement.scrollHeight)", part
                )
                expect(button("Convert to EPUB")).to_be_in_viewport(ratio=1)
            expect(page.locator("body")).to_have_css("font-family", re.compile("Geist"))
            shot("configure")
            # Mistakes are explained next to their fields.
            page.locator("input[name=isbn]").fill("123")
            button("Convert to EPUB").click()
            expect(page.locator("main")).to_contain_text("Check your ISBN-10")
            expect(page.locator("input[name=isbn]")).to_be_focused()
            shot("invalid")
            page.locator("input[name=isbn]").fill("")
            # Leaving asks first, and Escape changes nothing.
            button("Start Over").click()
            expect(page.get_by_role("alertdialog")).to_contain_text("Start Over?")
            expect(button("Delete and Start Over")).to_have_css(
                "background-color", "rgb(23, 23, 23)"
            )
            shot("confirm")
            page.keyboard.press("Escape")
            expect(page.get_by_role("alertdialog")).to_have_count(0)
            expect(button("Start Over")).to_be_focused()
            button("Convert to EPUB").click()
            expect(button("Stop Conversion")).to_be_visible()
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            frame = page.frame_locator("iframe")
            expect(frame.locator("body")).to_contain_text("The Harbour at Dawn")
            expect(frame.locator("body")).to_have_attribute("data-reader", "foliate")
            status = page.locator(".pager [role=status]")
            contents = page.get_by_label("Table of contents")
            expect(button("Previous page")).to_be_disabled()
            seen = set()
            while button("Next page").is_enabled():
                before = (contents.input_value(), status.inner_text())
                seen.add(before)
                button("Next page").click()
                page.wait_for_function(
                    """([i, s]) => document.querySelector('.reader select').value !== i
                    || document.querySelector('.pager [role=status]').innerText !== s""",
                    arg=list(before),
                )
            assert len({i for i, _ in seen}) > 1 and len(seen) > 2
            expect(status).to_contain_text("in this section")
            # A tap at the left edge and the arrow keys turn pages too.
            box = page.locator("iframe").bounding_box()
            before = status.inner_text()
            page.locator("iframe").click(position={"x": 12, "y": box["height"] / 2})
            expect(status).not_to_have_text(before)
            page.keyboard.press("ArrowRight")
            expect(status).to_have_text(before)
            assert frame.locator(".page").evaluate(
                """flow => { const box = flow.getBoundingClientRect(),
                    walker = document.createTreeWalker(flow, 4),
                    at = x => Math.floor((x - box.left) / box.width);
                while (walker.nextNode()) { const range = document.createRange();
                    range.selectNodeContents(walker.currentNode);
                    for (const r of range.getClientRects()) if (r.bottom > box.bottom + 1
                        || at(r.left) !== at(r.right - 1)) return false; }
                return true; }"""
            )
            page.get_by_label("Table of contents").select_option("2")
            expect(frame.locator("body")).to_contain_text("A bell rang out.")
            for name in ("Narrow", "Wide", "Download QA report"):
                expect(button(name)).to_have_count(0)
            expect(page.get_by_text("Compare extracted text")).to_have_count(0)
            shot("download")
            expect(page.get_by_text("0 initial findings", exact=False)).to_have_count(0)

            def download(name):
                with page.expect_download() as event:
                    button(name).click()
                return event.value.path().read_bytes()

            def delete():
                button("Clear Book").click()
                dialog = page.get_by_role("alertdialog")
                dialog.get_by_role("button", name="Clear Book").click()
                expect(page.locator("main")).to_contain_text("We cleared this book")

            def qa():
                """Use the observed report. The server copy is already gone."""
                assert not list((root / "jobs").iterdir())
                assert (
                    page.request.get(origin + "/api/capabilities").json()["currentJob"]
                    is None
                )
                return reports[-1].json()

            checked = []
            for revision in [1, 2]:
                raw = download("Download EPUB")
                report = qa()
                assert (
                    report["sha256"] == sha256(raw).hexdigest()
                    and report["revision"] == 1
                )
                checked.append(report["design"])
                if revision == 1:
                    button("Change the Template").click()
                    page.locator("[role=radio][value=fiction-saga]").check()
                    # Choosing a genre selects its first design and restyles the book.
                    page.get_by_label("Genre").select_option("Fantasy")
                    expect(
                        page.locator("[role=radio][value=fantasy-atlas]")
                    ).to_be_checked()
                    expect(
                        page.get_by_role("radiogroup", name="Template").get_by_role(
                            "radio"
                        )
                    ).to_have_count(6)
                    page.locator("[role=radio][value=fantasy-moonfall]").check()
                    expect(
                        page.frame_locator("iframe").locator("body")
                    ).to_contain_text("The tide turned.")
                    shot("genre")
                    button("Review Details").click()
                    expect(page.locator("main")).to_contain_text("Template: Moonfall")
                    expect(button("Download Current EPUB")).to_have_count(0)
                    page.route("**/events", lambda route: route.abort())
                    button("Convert Again").click()
                    dialog = page.get_by_role("alertdialog")
                    expect(dialog).to_contain_text("even if the conversion fails")
                    expect(button("Keep Editing")).to_be_focused()
                    expect(button("Keep Editing")).to_have_css("outline-style", "none")
                    expect(button("Replace EPUB")).to_have_css(
                        "background-color", "rgb(23, 23, 23)"
                    )
                    page.keyboard.press("Tab")
                    expect(button("Replace EPUB")).to_be_focused()
                    # A white ring inside the black button, where grey would not show.
                    expect(button("Replace EPUB")).to_have_css(
                        "outline-color", "rgb(255, 255, 255)"
                    )
                    assert download("Download Current EPUB") == raw
                    expect(dialog.get_by_role("status")).to_contain_text(
                        "Download requested"
                    )
                    button("Replace EPUB").click()
                    expect(button("Download EPUB")).to_be_visible(timeout=30000)
            assert checked == ["fiction-side-a", "fantasy-moonfall"]
            delete()
            expect(button("Select File")).to_be_enabled()
            assert not list((root / "jobs").iterdir())
            page.unroute("**/events")

            # A book made here can come back, be repaired and then restyled.
            (folder / "Again.epub").write_bytes(raw)
            page.locator("#browse").set_input_files(folder / "Again.epub")
            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=20000
            )
            expect(page.locator("[role=radio][value=apply_template]")).to_be_checked()
            page.locator("[role=radio][value=preserve_formatting]").check()
            button("Review Details").click()
            expect(page.locator("input[name=title]")).not_to_be_editable()
            button("Check EPUB").click()
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            assert qa()["route"] == "native"
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            button("Change the Template").click()
            page.locator("[role=radio][value=apply_template]").check()
            page.locator("[role=radio][value=fiction-hearth]").check()
            shot("epub-format")
            button("Review Details").click()
            expect(page.locator("input[name=title]")).to_have_value(
                "The Harbour at Dawn"
            )
            page.locator("input[name=title]").fill("The Harbour Again")
            page.get_by_role("checkbox", name="Chapter 2").uncheck()
            button("Convert Again").click()
            button("Keep Editing").click()
            expect(page.locator("input[name=title]")).to_have_value("The Harbour Again")
            button("Convert Again").click()
            button("Replace EPUB").click()
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            restyled = download("Download EPUB")
            assert qa()["design"] == "fiction-hearth"
            with ZipFile(BytesIO(restyled)) as z:
                assert "Chapter 2" not in z.read("EPUB/nav.xhtml").decode()
                assert "The Harbour Again" in z.read("EPUB/content.opf").decode()
                assert "A bell rang out." in " ".join(
                    z.read(n).decode() for n in z.namelist() if n.endswith(".xhtml")
                )
            delete()
            expect(button("Select File")).to_be_enabled()
            raw_source = folder / "Unstyled.docx"
            raw_doc = Document()
            for line in (
                "THE LAST HORIZON",
                "A Novel",
                "Emily Carter",
                "© 2026 Emily Carter. All rights reserved.",
                "For my mother.",
                "ONE",
                "The Beginning",
                "The morning sun rose over the mountains.",
                "TWO",
                "The Road",
                "The trail led down to the valley.",
            ):
                if line.startswith(("©", "For my", "ONE", "TWO")):
                    raw_doc.add_page_break()
                raw_doc.add_paragraph(line)
            raw_doc.save(raw_source)
            page.locator("#browse").set_input_files(raw_source)
            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=20000
            )
            page.locator("[role=radio][value=apply_template]").check()
            page.locator("[role=radio][value=fiction-hearth]").check()
            button("Review Details").click()
            expect(page.locator("input[name=title]")).to_have_value("THE LAST HORIZON")
            expect(page.locator("input[name=author]")).to_have_value("Emily Carter")
            page.locator("input[name=title]").fill("Library title")
            page.locator("input[name=author]").fill("Library author")
            expect(live).to_contain_text("THE LAST HORIZON")
            expect(live).to_contain_text("Emily Carter")
            template_fonts = page.locator("[role=radio][value=template]")
            expect(template_fonts).to_be_checked()
            expect(page.locator(".fonts label").filter(has=template_fonts)).to_have_css(
                "background-color", "rgb(255, 255, 255)"
            )
            expect(page.locator(".fonts [role=combobox]")).to_have_count(0)
            page.locator("[role=radio][value=custom]").check()
            expect(page.locator(".fonts [role=combobox]")).to_have_count(5)
            page.get_by_role("combobox", name="Body Text").click()
            expect(page.get_by_role("listbox").get_by_role("option")).to_have_count(25)
            expect(page.get_by_role("option", name="Cinzel")).to_have_count(0)
            page.keyboard.press("Escape")
            for role, font in (
                ("title", "great-vibes"),
                ("subtitle", "lato"),
                ("author", "cinzel"),
                ("headings", "playfair-display"),
                ("body", "eb-garamond"),
            ):
                page.locator(f"[data-font-role={role}]").click()
                if role == "title":
                    menu = page.get_by_role("listbox")
                    expect(menu.get_by_role("option")).to_have_count(49)
                    for group in ("Serif", "Sans Serif", "Display", "Script"):
                        rows = menu.get_by_role("group", name=group, exact=True)
                        expect(rows.get_by_role("option")).to_have_count(12)
                    expect(menu.get_by_text("Serif", exact=True)).to_have_css(
                        "text-transform", "uppercase"
                    )
                option = page.locator(f'[role=option] [style*="sample-{font}"]')
                expect(option).to_be_visible()
                option.click()
            expect(page.locator(".fonts [style*=sample-]")).to_have_count(5)
            shot("fonts")
            chapters = page.locator(".chapters")
            expect(chapters.get_by_role("checkbox").first).to_be_checked()
            expect(chapters).to_contain_text("ONE")
            expect(page.get_by_text("Add a missed chapter")).to_have_count(0)
            cover = BytesIO()
            Image.new("RGB", (400, 600), "#1f4e5f").save(cover, "PNG")
            page.get_by_label("Cover image").set_input_files(
                {
                    "name": "cover.png",
                    "mimeType": "image/png",
                    "buffer": cover.getvalue(),
                }
            )
            expect(page.get_by_alt_text("New cover")).to_be_visible()
            expect(page.locator(".cover")).to_contain_text("600 pixels tall")
            cover_page = page.frame_locator("iframe").locator("img[alt]")
            expect(cover_page).to_have_count(1)
            shot("chapters")
            button("Remove Cover").click()
            expect(page.get_by_alt_text("New cover")).to_have_count(0)
            page.get_by_label("Cover image").set_input_files(
                {
                    "name": "cover.png",
                    "mimeType": "image/png",
                    "buffer": cover.getvalue(),
                }
            )
            button("Convert to EPUB").click()
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            report = qa()
            assert report["sections"] == 5 and report["coverPage"]
            assert report["fonts"]["body"] == "eb-garamond"
            expect(page.locator(".bare")).to_have_count(0)
            reading = page.frame_locator("iframe[title='eBook preview']")
            expect(reading.locator("body[data-reader]")).to_have_count(1)
            page.get_by_label("Table of contents").select_option(index=1)
            inside = next(f for f in page.frames if f.url.endswith("/reader.html"))
            inside.wait_for_function(
                """names => names.every(n => [...document.fonts].some(
                    f => f.family.includes(n) && f.status === 'loaded'))""",
                arg=["Great Vibes", "Lato", "Cinzel"],
            )
            shot("fonts-result")
            assert report["options"]["autoRepair"] is True
            assert report["elementCounts"]["dedication"] == 1
            assert report["wordLayout"]["manualBreaks"] == 4
            assert report["sha256"] == sha256(download("Download EPUB")).hexdigest()
            delete()
            expect(button("Select File")).to_be_enabled()

            # A locked file says so, and nothing internal shows.
            locked = PdfWriter()
            locked.add_blank_page(300, 400)
            locked.encrypt("synthetic")
            locked.write(folder / "locked.pdf")
            page.locator("#browse").set_input_files(folder / "locked.pdf")
            button("Upload File").click()
            expect(page.locator("h1")).to_contain_text("Read This File", timeout=20000)
            expect(page.locator("main")).to_contain_text("password-protected")
            expect(page.locator("main")).not_to_contain_text("extracting")
            shot("locked")
            button("Choose Another File").click()
            expect(button("Select File")).to_be_enabled()

            # Repeated headers are left out by default. Chapters can be corrected.
            headed = canvas(folder / "Headed.pdf")
            for i in range(5):
                headed.setFont("Helvetica", 8)
                headed.drawString(35, 535, "THE LONG TIDE")
                headed.drawString(200, 20, str(i + 1))
                if i in (0, 3):
                    headed.setFont("Helvetica-Bold", 22)
                    headed.drawString(35, 470, "Chapter 1" if not i else "Chapter 2")
                if i in (1, 4):
                    headed.setFont("Helvetica-Bold", 13)
                    headed.drawString(35, 470, "Low Tide" if i == 1 else "High Tide")
                headed.setFont("Helvetica", 12)
                headed.drawString(35, 420, f"Mara walked past lamp {i + 1} and waited.")
                if i == 2:
                    headed.drawString(20, 340, "left")
                    headed.drawString(270, 340, "right")
                headed.showPage()
            headed.save()
            page.locator("#browse").set_input_files(folder / "Headed.pdf")
            page.get_by_label("PDF Language").select_option("en-GB")
            shot("language")
            button("Upload File").click()
            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=60000
            )
            page.locator("[role=radio][value=apply_template]").check()
            page.locator("[role=radio][value=fiction-hearth]").check()
            button("Review Details").click()
            expect(page.locator("select[name=language]")).to_have_value("en-GB")
            expect(page.locator("#removeRunning")).to_be_checked()
            low = page.get_by_role("checkbox", name="Low Tide", exact=True)
            expect(low).not_to_be_checked()
            expect(page.locator(".chapters")).to_contain_text("share this layout")
            low.check()
            expect(page.get_by_role("checkbox", name="High Tide")).not_to_be_checked()
            page.locator("input[name=title]").fill("Long Tide: A Novel")
            page.get_by_role("checkbox", name="Chapter 2").uncheck()
            expect(button("Rename Chapter 2 in the table of contents")).to_have_count(0)
            button("Rename Chapter 1 in the table of contents").click()
            name = page.get_by_label("New name for Chapter 1")
            name.fill("Discarded")
            name.press("Escape")
            button("Rename Chapter 1 in the table of contents").click()
            name.fill("The First Lamp")
            name.press("Enter")
            expect(
                button("Rename The First Lamp in the table of contents")
            ).to_be_focused()
            shot("corrections")
            # A PDF without a title page can opt into one.
            expect(page.locator("#titlePage")).not_to_be_checked()
            page.locator("#titlePage").click()
            button("Convert to EPUB").click()
            expect(button("Download EPUB")).to_be_visible(timeout=60000)
            expect(page.locator(".bare")).to_contain_text("No Cover Added")
            with page.expect_download() as event:
                button("Download EPUB").click()
            assert event.value.suggested_filename == "Long Tide A Novel.epub"
            with ZipFile(event.value.path()) as z:
                text = " ".join(
                    z.read(n).decode() for n in z.namelist() if n.endswith(".xhtml")
                )
                assert "THE LONG TIDE" not in text and "lamp 5" in text
                assert "Page 3 of the original" in text and 'class="page-image"' in text
                nav = z.read("EPUB/nav.xhtml").decode()
                assert "Chapter 2" not in nav and "Chapter 1" not in nav
                assert "The First Lamp" in nav and "Chapter 1" in text
                assert "Low Tide" in nav and "High Tide" not in nav
                assert "High Tide" in text
            delete()
            expect(button("Select File")).to_be_enabled()

            # A picture book keeps its pages, with its words behind the pictures.
            art = Image.effect_noise((320, 320), 90).convert("RGB")
            art.save(folder / "art.png")
            pictures = canvas(folder / "Pictures.pdf")
            wide, tall = pictures._pagesize
            for i in range(6):
                pictures.drawImage(
                    str(folder / "art.png"), 0, tall * 0.25, wide, tall * 0.75
                )
                pictures.setFont("Helvetica", 16)
                pictures.drawString(35, 60, f"Pip found star number {i + 1}.")
                pictures.showPage()
            pictures.save()
            page.locator("#browse").set_input_files(folder / "Pictures.pdf")
            button("Upload File").click()
            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=60000
            )
            expect(page.locator("main")).to_contain_text("looks like a picture book")
            expect(page.locator("[role=radio][value=preserve_layout]")).to_be_checked()
            shot("pictures")
            button("Review Details").click()
            page.locator("input[name=title]").fill("Pip")
            page.locator("input[name=author]").fill("Lee Park")
            button("Convert to EPUB").click()
            expect(button("Change the Format")).to_be_visible(timeout=60000)
            expect(page.locator(".pager [role=status]")).to_have_text("Page 1 of 6")
            with ZipFile(BytesIO(download("Download EPUB"))) as z:
                assert "star number 4" in z.read("EPUB/page-4.xhtml").decode()
            delete()
            page.set_viewport_size({"width": 390, "height": 844})
            expect(page.locator(".mobile-step")).to_be_hidden()
            page.locator(".drop").evaluate(
                """(target, data) => {
                const transfer = new DataTransfer();
                transfer.items.add(new File([Uint8Array.from(atob(data), c => c.charCodeAt(0))], "sample.docx"));
                target.dispatchEvent(new DragEvent('drop',{dataTransfer:transfer,bubbles:true}));
            }""",
                base64.b64encode(source.read_bytes()).decode(),
            )

            def enter(name):
                target = button(name)
                expect(target).to_be_enabled(timeout=20000)
                for _ in range(40):
                    if target.evaluate("el => document.activeElement === el"):
                        page.keyboard.press("Enter")
                        return
                    page.keyboard.press("Tab")
                raise AssertionError(name)

            expect(page.locator("h1")).to_contain_text(
                "Choose Your eBook Format", timeout=20000
            )
            expect(page.locator("[role=radio][value=preserve_layout]")).to_be_disabled()
            enter("Review Details")
            expect(page.locator("input[name=title]")).to_have_value("The Harbour")
            enter("Convert to EPUB")
            enter("Stop Conversion")
            enter("Review Settings")
            expect(page.locator("h1")).to_contain_text("Choose Your eBook Format")
            enter("Review Details")
            enter("Convert to EPUB")
            enter("Stop Conversion")
            enter("Retry Conversion")
            expect(button("Download EPUB")).to_be_visible(timeout=30000)
            assert download("Download EPUB").startswith(b"PK")
            assert not list((root / "jobs").iterdir())
            assert (
                page.request.get(origin + "/api/capabilities").json()["currentJob"]
                is None
            )
            # A second download is local even with the network disconnected.
            page.context.set_offline(True)
            try:
                assert (
                    sha256(download("Download EPUB")).hexdigest()
                    == reports[-1].json()["sha256"]
                )
            finally:
                page.context.set_offline(False)
            page.reload()
            expect(button("Select File")).to_be_enabled()
            expect(button("Download EPUB")).to_have_count(0)
            # Unfinished drafts still time out, independently of completed books.
            page.locator("#browse").set_input_files(source)
            expect(button("Review Details")).to_be_visible(timeout=20000)
            db = Redis.from_url(url)
            job_id = page.request.get(origin + "/api/capabilities").json()[
                "currentJob"
            ]["id"]
            key = "bh:job:" + job_id
            job = json.loads(db.get(key))
            assert 590 < job["deadline"] - time.time() <= 600
            job["deadline"] = time.time() - 1
            db.set(key, json.dumps(job), keepttl=True)
            page.reload()
            expect(button("Select File")).to_be_enabled()
            for _ in range(60):
                if not list((root / "jobs").iterdir()):
                    break
                time.sleep(0.1)
            assert not list((root / "jobs").iterdir())
            assert not errors, errors
            (folder / "report.json").write_text(
                json.dumps(
                    {
                        "browser": browser.version,
                        "fixture": source.name,
                        "widths": [390, 1440],
                        "verifiedRevisionHashes": checked,
                        "passed": [
                            "capability outage and recovery",
                            "dismiss errors and restore focus",
                            "file-specific guidance",
                            "unlabeled Word structure and preset conversion",
                            "EPUB repair followed by a template",
                            "cover preview, removal and upload",
                            "plain-language refusal",
                            "running header removal and chapter correction",
                            "PDF chapter suggestions and downloaded navigation",
                            "title-based file name",
                            "file picker",
                            "drop",
                            "disabled layout",
                            "Back to Format",
                            "inline field errors",
                            "in-page confirmation",
                            "picture book detection and fixed layout",
                            "changed settings after cancelling",
                            "refresh",
                            "preview",
                            "polling",
                            "delete",
                            "keyboard navigation",
                            "cancel",
                            "retry",
                            "automatic purge, offline download and draft expiry",
                        ],
                    },
                    indent=2,
                ),
                encoding="utf-8",
            )
            print("Verified", checked)
        except Exception:
            print("Errors", errors, page.locator("body").inner_text()[:460])
            page.screenshot(path=str(folder / "failure.png"))
            raise
        finally:
            browser.close()


if __name__ == "__main__":
    main()
