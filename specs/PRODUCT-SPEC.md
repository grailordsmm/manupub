# Product Scope

An author or publisher visits one page, submits a manuscript, reviews its detected structure, chooses how to preserve or restyle it, and downloads a checked eBook with a report. Access is free and requires no registration. Each browser keeps one current book until the visitor starts over. Exclude installed clients, accounts, saved projects, permanent libraries, dashboards and manuscript rewriting.

## Delivery Boundaries

| Scope | Required result |
|---|---|
| First working proof | Raw and styled DOCX through reflowable EPUB 3 with content comparison. Demonstrate all three designs and source style preservation. |
| Initial public target | Add legacy DOC, existing EPUB validation and safe repair, metadata, cover, navigation, preview, report, reconfiguration, deletion and anonymous abuse controls. Core conversion works without AI. |
| Extended routes | PDF reflow and fixed layout, OCR for scans and conditional AI assistance. Qualify each route independently. |

This release grouping is a development default based on the priorities in the discussion. Follow the [roadmap](ROADMAP.md) for engineering order. Start with one book per job. Batch upload remains a later option.

## Pages and Blog

By owner decision on 2026-12-28, the site also has a blog at /posts and written pages, kept as Markdown in the repository. They are static and separate from the converter, which stays on one page. There is no content management system, sign-in or database for them.

## Product Invariants

- Select Keep My Formatting by default when the book supports it. For picture books, comics and illustrated cookbooks whose design depends on page placement, preselect Keep the Page Layout. Visitors can switch between available [formatting modes](FORMATTING-ENGINE.md). Within fixed PDF output, automatically select the engine, preserve declared spreads, detect comic panels and retain complex pages as images without asking for settings or confirmation. When a PDF has double pages, offer Single Pages, selected by default, and Double Pages.
- Preserve the author's words, reading order and meaningful formatting. Explain reflow limitations before conversion. Surface uncertain decisions for review.
- Deliver a checked EPUB. Avoid guarantees of retailer acceptance or exact appearance across readers.
- Expose only enabled capabilities and actual results. A user can change the design without uploading again, return later in the same browser, or delete the files by starting over.
- A successful journey ends with an accessible preview, a downloadable EPUB and an accurate validation summary. See [acceptance tests](TESTING.md).
