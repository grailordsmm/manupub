# Acceptance and Regression Testing

Build the fixture library before integrating engines. Use synthetic or authorized, de-identified samples. For each fixture record source format, expected route, ordered text and object inventory, allowed changes, expected warnings, review choices and reference renderings. Have a human check the baseline independently of the extractor.

| Fixture | Required observation |
|---|---|
| Raw fiction DOC and DOCX | Matching chapter order, no duplicate chapter labels and a valid result for each template |
| [Word style gallery](../tests/test_word_styles.py) | Verify book and chapter subtitles, inherited and localized styles, outline overrides, native lists, quotes, inline marks and direct cancellations. Compare Preserve and a preset and run EPUBCheck. |
| [Word openings](../tests/test_word_openings.py) | Check four-line title pages, chapter subtitles and first-paragraph styling with and without Word styles. Check author suggestions, repeated headings, ordered runs, navigation, page boundaries, legal text and ordinary short prose. |
| Unstyled Word prose | Verify repeated sentence-case titles before dialogue, abbreviated chapter labels and two-line titles. Reject consecutive numbers, chapter references in sentences and weak patterns within explicit chapters. |
| Book Pages | Check all 13 toolbar buttons with no heading control, draft retention across toggles, styling-only edits, lists, alignment, links and rules in the preview and exported EPUB. Reject empty bodies and unsafe links. |
| Styled novel | Preserve indents, italics, headings and scene dividers. A template change keeps text intact and reuses extraction |
| Nonfiction | Nested headings, numbered lists and TOC links retain hierarchy |
| Poetry | Stanza gaps, significant spaces and hard line breaks survive |
| Academic book | Tables, citations, superscripts, footnotes and backlinks remain connected |
| Illustrated children's book | Fixed pages match count, aspect ratio and placement without clipping |
| [Advanced fixed pages](../tests/test_advanced_fixed.py) | Compare rendered pages in Chromium, confirm live glyphs and font loading, restricted-font fallback, layer order, spread sides, gutter order, tap to zoom and return, cover and bookmarks. Check EPUBCheck and rejection of a changed page. |
| Print novel PDF | Reconstruct paragraphs and retain genuine repeated prose while flagging uncertain running headers |
| [Plain and typeset PDFs](../tests/test_pdf_structure.py) | Check chapter labels, tags, bookmarks, verse, double spacing, page boundaries and printed contents. Recover only corroborated headings. Distinguish overprinted cells from repeated lines. Retain uncertain hyphens. Force missing or reordered text, lost links or emphasis and a moved picture. Check the rebuilt text, assets, EPUB markup and unchanged source bytes. |
| PDF recovery | Preserve a page when an extracted cell disappears. Download a reflow with four complex pages and one readable page. Convert an entirely ambiguous PDF through the CLI. Force a final comparison failure in the worker and check its fixed preview, original page order, stages, metadata, applied options and fresh EPUBCheck pass. Confirm a changed source or failed fallback leaves no download. |
| [PDF chapter review](../tests/test_jobs.py) | Accept and rename a suggestion, leave another unchecked, change header removal and switch reflow modes. Verify downloaded navigation and untouched body text. Check suggestions in the [browser journey](../examples/qualify_web.py). |
| Scanned and mixed PDF | OCR runs only where needed. Compare to a human transcript and surface uncertain words |
| Unsupported manuscripts | Exclude IDML and INDD from capabilities and the file picker. Reject both before queueing with HTTP 415. |
| Damaged and clean EPUB 2 and 3 | Resolve known faults, retain version and source bytes, refuse ambiguous destructive fixes, stop repeated repairs |
| Multilingual book | Preserve Unicode, writing direction and emphasis. Report fallback fonts |
| Large manuscript | Measure time, memory, temporary disk, queue delay and cost. Verify timeout cleanup and admission limits |

## Author-Facing Copy

For interface-only changes use the static export with simulated responses. Check that the original hero stays, staging excludes PDF, the shown draft limit follows capabilities, and verification explains a disabled upload. Check Add versus Edit, inline cover and page errors, accessible actions, restricted EPUBs, lost report access, replacement warnings, PDF fallback and confirmed removal. Ensure warning counts match visible items and download text claims only a request.

At phone and desktop widths check that the header logo redraws its “m” and stays still and complete under reduced motion, that the favicon loads and that the footer shows the logo and the changing country. Check each footer destination, direct visits to FAQ answers and closing and reopening an answer. Keep the header and footer during conversion, with footer links that open a new tab.

Check that the four publishing logos load locally without a heading, links or hover effects. Check that reviews crossfade every five seconds without horizontal movement, including during hover, keyboard focus and reduced motion. Arrow keys wrap through the reviews. Swiping leaves the review unchanged. Check for a stable height, one accessible review and no visible controls or count.

## When to Test

Match the checks to the change. This rule decides when the checks below run.

| Change | Run |
|---|---|
| Minor: styling, wording, documentation, a small fix in one component | No test suite. For web code, the type check and build, which also updates the local app |
| Major, interface only: new or replaced components, a changed step or layout | The type check, the build and a short browser check of the screens and controls that changed. No conversion and no EPUBCheck |
| Major, conversion: parsing, formatting, packaging, validation, book designs | The Python tests of that area, with EPUBCheck |
| Major, across the app: upload, settings sent to the converter, jobs, API, download | The [web qualification](#local-browser-checks), once, at the end |
| Security, deployment or a release | The [staging](#phase-13-staging-checks) and [production](#phase-14-production-qualification) checks |

The web qualification converts several books and runs EPUBCheck on each, so it is never a check for the interface alone. After a small correction, repeat only the check that failed. Run one full suite at a time, because parallel runs exhaust the memory of the development PC and cause false timeouts. When a change seems to need more than this table says, ask the owner first.

## Conversion Regressions

Every conversion failure gets a case before its fix.

1. Reproduce the fault with invented text in a new file in [tests/regressions](../tests/regressions). Never copy text from a real manuscript.
2. Run `python -m pytest tests/test_regressions.py -k name` and see it fail for the reported reason.
3. Fix the converter, then run `python tools/check.py`.

A case is JSON with these fields. An unknown field fails the test.

| Field | Content |
|---|---|
| `problem` | One sentence on what went wrong. A failing test shows it |
| `source` | `docx` or `pdf` |
| `paragraphs` | For Word: `text` and optionally `style`, `bold`, `italic` and `page_break` |
| `pages` | For PDF: a list of `[x, y, text, size]` for each page of 420 by 560 points. Size is optional |
| `options` | For PDF: `remove_running` |
| `expect.text` | All the text of the book in order, written by hand and not copied from the output |
| `expect.toc` | Optional contents entries in order. Pages before the first chapter appear under the book title, which is always `Regression` |

Each case is converted with Preserve and a template and must pass EPUBCheck and the source check. The test then reads the words and contents from the EPUB without the converter's code. Faults that need tables, pictures, notes, DOC or EPUB input belong in the Python test of that area.

`python tools/check.py` chooses the tests from the uncommitted files, following [when to test](#when-to-test). Interface and wording changes choose none. It finds EPUBCheck, Java, Redis and Chrome in their [usual places](DEVELOPMENT.md#verify), stops if EPUBCheck is missing and lists every skipped test. It does not replace the web, staging or release checks.

## Automated Checks

1. Pytest units cover schema round trips, invalid references, routing, template mappings, AI rejection, repair limits and every [state transition](ORCHESTRATION.md). Include duplicate workers, stale results and expiry during generation.
2. Integration tests run actual enabled converters and EPUBCheck. Inject unavailable engines, provider timeout, exhausted budget, invalid AI labels, failed packaging and process restart. Assert predictable fallbacks, no double billing and no stale publications.
3. Playwright covers upload through download, keyboard-only use, narrow and wide browser windows, page turns in the reader, incompatible controls, adjustments, refresh, SSE interruption, polling, cancellation, error recovery, expired access and deletion. Verify downloaded bytes match the checked revision.
4. Use controlled negative fixtures for mismatched formats, archive limits, unsafe paths, active preview content and cross-session access. Verify no external AI calls without consent, no samples in logs and no remaining job data after purge.

## Release Evidence

For each enabled route retain fixture IDs, tool versions, gate reports, reference comparisons, manual reader checks, latency percentiles, peak resources and cost per job. Require zero unexplained content differences, zero blocking validation findings and passing privacy tests. Benchmark OCR accuracy, visual fidelity, throughput and spend before setting numeric thresholds. Record accepted thresholds and failures in the [roadmap](ROADMAP.md). An untested route stays disabled.

## Local Service Checks

[API and queue tests](../tests/test_jobs.py) run against an isolated Redis executable, including duplicate submissions and deliveries, adjustment, stale ticket rejection, review and repair, active cancellation, lease recovery, live SSE and replay, deletion, orphan cleanup, renewal on each visit and lapsed jobs. The [HTTPS exercise](../examples/qualify_jobs.py) uses an actual loopback socket and temporary TLS trust. Follow the [local setup](DEVELOPMENT.md#local-backend). These checks cover backend behavior. Public admission tests remain a separate milestone.

## Local Browser Checks

Run the [web qualification](../examples/qualify_web.py) using the [local instructions](DEVELOPMENT.md#local-web-app). Require a real exported build, synthetic DOCX, real workers and EPUBCheck. Check every step for overflow at 390 and 1440 pixels. Test IDML and INDD rejection, disabled layout, keyboard file selection and navigation, drag and drop, Back, reload, preview navigation and comparison, two checked revisions, interruption of the event stream, cancellation, a new upload from the tab after cancelling or failure, in-page confirmation, field errors, 20-minute cookies, renewal of an active draft, expiry of an idle one after 10 minutes, deletion of the server copy on delivery and the notice when files are gone. Check that a picture book selects fixed pages with its words included. Check the locked PDF explanation, language choice, repeated header notice and removal, a chapter correction and the title-based file name. Verify each downloaded revision against the corresponding QA hash. Report other browsers and source routes separately.

## Phase 13 Staging Checks

Run the [private staging exercise](DEVELOPMENT.md#private-windows-staging) and the complete Python test suite. Require HTTPS proxy admission, IP and session limits, spoofed IP replacement, a Chromium upload and reset, a real sandboxed conversion, SSE reconnect, a restrictive preview policy, foreign-session denial, matching download hash, deletion, expiry during an active attempt and a sweep after job-record loss. The isolation probe must read its own input, fail to modify it, fail to read a different directory and fail to connect to a listening host socket that a control client can reach.

The [job tests](../tests/test_jobs.py) also exercise archive rejection, active preview markup removal, queue saturation, cleanup retry, storage pressure, wrong challenge action or hostname and verifier timeout. Treat live Cloudflare behavior, the eventual host firewall and sustained load as separate checks.

## Phase 14 Production Qualification

Compare cold launches using newly prepared runtimes. The sandbox probe imports independent module groups concurrently inside the same capability-free AppContainer before generating a synthetic EPUB and validating it. Its five helpers exit before Java launches. Require all imports, file and network canaries and EPUBCheck to pass. The sandbox timer excludes runtime copying and service setup. The breakdown includes imports and canaries, remaining imports and book generation, EPUBCheck and the residual launch and teardown time. Do not compare a repeat launch of a previously loaded runtime to a fresh run.

Use the [private staging setup](DEVELOPMENT.md#private-windows-staging) with four logical processors and at least 8 GiB free plus room for scratch files. Run `python -m examples.qualify_production`. Retain the timestamped directory under `out/production-qualification` privately. A failed run can leave partial evidence. Require a successful exit and a fresh summary.

The fixture matrix includes 18 jobs in six batches with one worker. It covers four Word designs including preservation, intact EPUB 3, EPUB 2 and 3 repair and larger synthetic inputs. The runner waits 61 seconds before a batch would exceed the staging IP upload allowance. It records latency through download, including queue time. Batch duration includes deletion. Inspect load.json for individual timings and sampled resource peaks, QA files for validation and readers.json for EbookLib and Chromium EPUB.js checks at 390 and 768 pixels. Review screenshots and actual books independently, including navigation, emphasis, clipping and hardware readers.

[summary.json generation](../examples/production_report.py) verifies the matrix, reader coverage and downloaded hashes against QA. Per-route nearest-rank percentiles include mixed batches. With nine observations per route the p95 and p99 both represent the slowest job. Throughput, resource peaks and cost use only the two single-route batches per route. Sampled process memory can count shared pages more than once. These short bursts cannot establish sustained capacity.

To recheck a run and price it, set the following PowerShell variables to the run directory and actual provider rates, then run

```powershell
python -m examples.production_report $runDirectory --host-usd-hour $hostHourlyRate --epub-usd-gb $egressRate
```

The estimate divides active host time and downloaded EPUB egress in decimal GB by completed jobs. It excludes idle time, cooldowns, retries, other traffic, storage and external services. Missing rates produce null. Run `python -m unittest tests.test_production_report` for synthetic report tests. Before opening admission, repeat under sustained load on the target host, document failures and costs, complete privacy and manual reader checks and record accepted limits in the roadmap.

## Output Audit

Run the [conversion audit](OUTPUT-AUDIT.md) before changing conversion logic. Preserve a local baseline, verify source hashes after the run and compare each applicable design. Use the CLI in the development guide for diagnostic spine comparisons. Inspect mismatches against the original, including whitespace, paragraph boundaries, inline formatting and artwork. Never use a normalized match as authorization to rewrite text. Exercise blank print pages, raised ordinals, alternating folios, centered section labels, outlined title art, closing rules and fixed raster dimensions with tests/test_pdf.py.

For PDF Preserve changes run tests/test_pdf_fonts.py with tests/test_pdf.py. Exercise synthetic CFF and TrueType programs, unavailable permissions, missing glyphs, label families, resource digests and template isolation. Compare packaged fonts in an EPUB-aware reader with publication fonts enabled for both editions. Raw XHTML previews may use system fonts for obfuscated resources.

## Word Preset Rendering

Run `python -m pytest tests/test_word_patterns.py` for recurring typography, short asides, saved hierarchy, ordered and ambiguous contents, warnings, decision bands, corrections and external references. Run the paired [Word benchmark](WORD-BENCHMARK.md) for changes to inference or scoring. Keep the evaluation split out of fitting. Check per-role precision, recall, F1, exact books, chapter locations and source integrity. In Chromium at 390 and 1440 pixels, verify a suggested chapter starts unchecked, accept and rename one, leave another unchecked and inspect the downloaded navigation.

Run `python -m pytest tests/test_word_chapters.py tests/test_word_review.py tests/test_jobs.py` with POI, Redis and EPUBCheck. Check joined chapter headings, navigation, preserved boundaries, automatic repair and internal override compatibility. In the browser verify concise counts, metadata, cover selection and conversion without manual review.


Run `python -m pytest tests/test_word_elements.py` with EPUBCheck and CHROMIUM_PATH. Check the 43-category inventory, separate list and table classes, unchanged runs, navigation, cached TOC and converted fields, typed patterns, false positives and rendered chapter measurements at 390 pixels. Exercise legacy DOC separately through POI with the Word layout and structure tests.

Run `python -m pytest tests/test_word_layout.py` with POI and EPUBCheck. The synthetic binary fixture is read directly. Do not launch desktop office software or query printers. Verify Roman and decimal section numbering, inline and inherited breaks, continuous sections, saved wraps, front matter, left-out headers, direct CSS breaks, navigation and spine entries. The browser journey checks region assignments and downloads the five-section template result.

Set CHROMIUM_PATH and run python -m pytest tests/test_engine.py -k word_preset to check computed title sizes, heading margins, alignment, paragraph spacing, opening indents and dedication styling in the exported XHTML. Run python -m examples.qualify for EPUBCheck and navigation across all three presets and Preserve.

Run python -m pytest tests/test_word_structure.py with EPUBCheck and POI for unstyled Word input, explicit heading hierarchy, false positives, metadata, ordered content and navigation across all presets and Preserve. The browser exercise includes a plain two-chapter DOCX with an unlabeled title page.

## Conversion Review Fixes

Run `python -m pytest tests/test_word_simplify.py tests/test_chapters.py tests/test_pdf_reflow.py tests/test_pdf.py tests/test_jobs.py` with POI, Redis and EPUBCheck. Check that simplified features keep their text and warn, chapter choices move only section and contents entries, new chapter names change the contents but not the text, hyphens and page breaks rejoin prose, one complex page does not make the whole book pictures, oversized fixed layouts lower their quality, and refusals reach the page as fixed sentences without worker text.

## Generated Files

Run `python -m pytest tests/test_markup.py`. It checks file names, joined runs, that every ID has a link and every class a rule, stylesheet pruning and order, and that an edited page is detected. After changing the markup or stylesheet, also build the same books before and after and compare each visible character's position and style in Chromium.

## Restyled EPUB

Run `python -m pytest tests/test_epub_source.py tests/test_jobs.py` with Redis and EPUBCheck. Check that EPUBs from Manupub and other tools keep text, emphasis, links, notes, lists, tables and pictures in every template, that unsupported content withholds templates with a reason, and that repair without a template still works. The [web journey](../examples/qualify_web.py) re-uploads a downloaded book, repairs it, then applies a template.

## Template Samples

Run `python -m pytest tests/test_phases.py -k "template or genre"`. Check all 78 generated samples against the catalog, require distinct local divider artwork and compare its bytes in the EPUB and preview. Both “Chapter One” and “1” must retain their text and the original scene marker. Preserve mode must add no divider. With Chromium configured, the font tests also decode each heading’s background after a font change.

The same command requires three distinct heading structures in each genre, 78 different copyright layouts and a minimum pause below each chapter title. After a layout change, also measure the rendered pages at phone, e-reader and tablet sizes, with openings in prose, verse, quotations and lists.

Review the same neutral heading and passage in each design, with and without a separate numeral. Check the narrow sample title pages at 320 pixels and 20-pixel text for words split across lines, especially Ember, Campfire, Front Porch and Ascent. Check the download in a reader that ignores backgrounds when qualifying hardware.

## Template Fonts

In Configure, check that each font group contains 12 names, the group label stays visible and the names are indented. Verify that the first menu loads nearby faces, that all 48 appear in their typefaces as you scroll, and that a keyboard jump loads the chosen face. Body Text offers the 24 text families plus Template Font.

Run `python -m pytest tests/test_google_fonts.py`. Check that designs name bundled fonts with web-safe fallbacks and embed exactly those they use, that bundled files are intact, licensed and static, and that each choice reaches its elements in every design. Set CHROMIUM_PATH for the rendered checks and EPUBCHECK_JAR for package validation.

## Finished EPUB in the Web Reader

After changing the reader, build the web app, set CHROMIUM_PATH and run `python -m pytest tests/test_epub_reader.py`. It opens EPUB files in the real frame and checks their own styles and fonts, internal links, facing pages, right-to-left order, comic panels and read-aloud books and a hostile book that must neither run, navigate nor load anything. Firefox and WebKit are covered when their Playwright builds are installed.

## Live Preview and Unformatted Manuscripts

Run `python -m pytest tests/test_draft.py`. Check that typed blank lines, tabs and date lines give way to the design, that an unusual blank line stays, and that the draft holds the author’s text with every design. The [web journey](../examples/qualify_web.py) switches designs on the uploaded book and expects no new request except for fonts.

## Web Styling

A few class names carry no style and exist for the browser checks: pick, hero, formats, drop, features, supported, facts, chapters, reader, pager and mobile-step. After changing styles, run `npm.cmd --prefix apps/web run check` and the [web journey](../examples/qualify_web.py), then review its screenshots at 390 and 1440 pixels.

## Added Pages, Covers and the Live Preview

Run `python -m pytest tests/test_pages.py tests/test_jobs.py::test_configure_previews_and_covers`. Check original text prefills, whole-page replacement without duplicates, unchanged headings, missing sections, reading order, escaped text, original title and byline, OPF metadata edits, replacement covers, chapter spacing and PDF choices. Reject duplicate, unselected, blank or unsupported additions. The rules of an uploaded EPUB must load nothing in its preview. The [web journey](../examples/qualify_web.py) checks switches, retained drafts, blank-field focus, preview text, covers and fonts.

## Layout and Formatting Detection

For automatic fixed pages, set `EPUBCHECK_JAR`, `CHROMIUM_PATH` and `MANUPUB_TEST_REDIS` as described in [development](DEVELOPMENT.md). Build the web export and set `MANUPUB_TEST_ADVANCED_WEB=1` to include the browser journey. Run `python -m pytest tests/test_advanced_fixed.py tests/test_jobs.py::test_advanced_fixed_job tests/test_jobs.py::test_routes[pdf]`. Check that a picture book proceeds without engine controls. Require the downloaded file to match the job hash. Cover invisible OCR, flattened art, comic gutters, recipes, source spreads, partial page failure and whole-book retry.

Run `python -m pytest tests/test_layouts.py` with EPUBCheck. Check picture books, comics, cookbooks, designed pages, novels with a map or plates and scans, the four ways an EPUB declares fixed pages, raw and formatted Word files, numbered titles against lists, both contents lists, landmarks, and the words, bookmarks and cover of fixed pages. Run the PDF tests as well after changing text recognition.


## Conversion Fidelity Follow-Up

Run python -m pytest tests/test_conversion_fidelity.py and the affected Word, PDF, draft and job tests. Check that a unique chapter in a header band survives, a labelled chart remains an image, and aligned numeric rows retain their cells. Verify native heading prefixes and continued ordered lists. Compare both modes on bold, unstyled and level-two headings. Evaluate new rules on a held-out authorized corpus before making field accuracy claims.

## Formatting Audit

Run `python -m pytest tests/test_formatting_audit.py` with the affected Word, PDF, markup and job tests after changing verse, dropped initials, Preserve spacing, picture sizes or table borders. Add every new list, address or speech pattern that is mistaken for a poem to the cases that must stay prose. Poems that are missed keep their words, so prefer a miss to a false match.
