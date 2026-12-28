# BookHiiv handoff

Claude and Codex take turns in this checkout. Follow the [shared workflow](AGENTS.md#shared-workflow-for-claude-and-codex). Before each local commit, add one entry covering its changes directly below this paragraph. Uncommitted changes need no entry.

## 2026-12-28 — Claude — optimized: generation engine (lone # scene breaks, combined history)

- **Combined commits.** At the owner's request, this commit replaces the five before it, from “added: pages (terms, privacy)” to the first “optimized: generation engine”. Their entries stay below. The hash 580cfbf in an older entry refers to the first of them and is no longer on `main`. The local branch `backup/before-squash-2026-12-28` keeps the originals.
- **Scene breaks.** `backend/word.py` and `backend/pdf/structure.py` recognize a single `#` on its own line as a scene break in every mode. In Word, table cells and list items are left alone. The author's marker stays in the book. This closes the `#` item in the entry below.
- **Docs and tests.** Updated `specs/FORMATTING-ENGINE.md` and `apps/web/content/pages/formatting-guidelines.md`. Added a test to `tests/test_word_elements.py` and extended `tests/test_pdf_structure.py`.
- **Checks.** The Word, engine, fidelity and PDF tests that cover the change passed, 224 in all with 3 skipped. A sample with `#` breaks converted in Preserve and Hearth. The web build and Ruff passed.
- **Skipped.** The remaining test files and the Word benchmark, because the change is limited to one marker. No real manuscript was tried.
- **Next.** Restart the local site on port 8012 to load the new engine code.

## 2026-12-28 — Claude — optimized: generation engine

The owner chose the commit name. It adds author guidelines and links to them. No conversion code changed.

- **Guidelines page.** Added `apps/web/content/pages/formatting-guidelines.md`, published at `/formatting-guidelines/`. It tells authors how to set up plain and formatted Word manuscripts so the engine recognizes their structure. Update it when the Word rules change.
- **Links.** `apps/web/components/site-footer.tsx` lists the page under Help. In `apps/web/app/steps.tsx`, the chosen format shows a note with a link for Word files, which opens in a new tab so the draft stays open. Updated `specs/UI-UX-SPEC.md`.
- **Checks.** Ran synthetic DOCX samples through extraction and structure detection. Five were converted in Preserve and Hearth, and all ten EPUBs were created. The web build passed. Chrome checks covered the note, the new tab, the preview and phone width.
- **Skipped.** The test suites, because only content and a small interface note changed. No DOC file or real manuscript was tried, so the DOC advice comes from the code and specs.
- **Open.** A single `#` typed as a scene break is read as ordinary text, and lists typed with hyphens stay paragraphs. The page advises against both. Recognizing a lone `#` is a possible next step.

## 2026-12-28 — Claude — updated: README for authors

- Rewrote `README.md` in plain language for authors, at the owner's request. It covers the five steps, accepted files, features, privacy and limits, and says the app is not public yet. Remove that line at launch.
- Moved the setup, commands and checks to the new `specs/DEVELOPMENT.md`. Pointed `AGENTS.md` and `specs/{API-SPEC,DEPLOYMENT,QUALIFICATION,TECH-STACK,TESTING,UI-UX-SPEC,WORD-BENCHMARK}.md` to it. Replaced its outdated note that DOC files with footnotes need a DOCX copy.
- Fixed the old genre designs anchor in `specs/QUALIFICATION.md`, which closes that open item from the pages entry below. A link to a generated staging report is now plain text.
- **Checks.** A script checked all local links and anchors in the README, `AGENTS.md` and the specs. It found only the two links fixed above. Skipped tests and builds, because only documentation changed.

## 2026-12-28 — Claude — removed: unused files

- Removed `apps/web/components/ui/card.tsx`, which nothing imports, and `Claude outputs/genre-templates-overview.png`, at the owner's request.
- Outside version control, deleted `CLAUDE-CONTINUE.md`, old test output, screenshots and backups in `out/`, and the build and test caches. The copy audit and interior design review moved to `out/reports/`. Kept `out/sample.docx`, `out/production-qualification/` and the files of the running local site.
- **Checks.** The web type check passed after removing the component. Skipped the test suites and web build, because no used code changed. `apps/web/.next` returns with the next build.

## 2026-12-28 — Claude — optimized: conversion fidelity

One commit for the DOC, DOCX and PDF conversion audit. Codex started the work and Claude finished it. All rules are local and deterministic, with no AI.

- **Source check.** Added `backend/source_check.py` and `backend/doc_text.py`. They read the upload again without Book JSON, POI or Docling and compare it with the finished EPUB. Reports carry `fidelity`, and an unexplained difference adds the `source_missing` warning without blocking delivery. `backend/__main__.py`, `backend/workers/engine.py` and `backend/pdf/conversion.py` call it.
- **Word.** Added `backend/word_numbering.py` for generated labels, linked styles and restarts. `backend/word*.py`, `chapters.py`, `epub.py`, `model.py` and `reasons.py` cover repeated and literary openings, single Heading 1 titles, partial contents matches, section titles, rejoined pasted lines and tabbed tables. Added `backend/notes.py` to link typed notes. XPath expressions are compiled once.
- **Legacy DOC.** `tools/ReadDoc.java` reads footnotes and endnotes and keeps more styles. `tools/install_poi.py` precompiles it. Added the synthetic `tests/fixtures/notes.doc`, made in Microsoft Word.
- **PDF.** `backend/pdf/{conversion,evidence,fixed,layout,ocr,reflow,source,structure}.py` handle turned pages and scans, drawings beside scanned text, unclear regions kept as pictures, columns between full-width lines, borderless, wrapped and continued tables, raised, symbol, continued and closing notes, nested bookmarks, split chapter headings and chapter openings on scans.
- **Review.** `backend/api/main.py`, `backend/word_review.py`, `apps/web/app/{matter,reader,steps}.tsx`, `api.ts`, `useBook.ts` and `apps/web/reader.ts` add paragraph role review, matching groups, a comparison of the file with the eBook, and pictures of uncertain scanned words.
- **Docs and tests.** Updated the affected specs and `tests/test_{pdf,word_styles}.py`. Added `tests/test_conversion_fidelity.py`. `examples/qualify_web.py` covers role review and the comparison. Its stale focus color now matches the white ring committed in 580cfbf.
- **Checks.** All 611 tests in 27 files passed in parallel groups with EPUBCheck, Java, Redis and Chromium. The web build, the full `examples/qualify_web.py` journey, Ruff lint and format passed. The [Word benchmark](specs/WORD-BENCHMARK.md) found 549 of 549 chapter starts with none extra, and 90 of 100 books had every decision right. The same synthetic books guided the changes, so this is regression evidence only. Word extraction took 0.54 seconds against 0.84. PDF speed and peak memory did not change.
- **Skipped.** No real manuscripts, real old scans, physical readers, public deployment or push. Chapter openings on scans were checked by hand and have no automated test. Clean, tilted, faded and blurred synthetic scans were measured by hand only.
- **Open.** Ten academic benchmark books miss one section title each. Chapters separated only by page breaks get no navigation. Scan regions share one OCR setting, and only English data is installed. DOC checks cannot see pictures or hidden text.
- **Next.** Restart the local site on port 8012, which predates these changes. Then test 10 to 20 authorized manuscripts kept outside the checkout. `CLAUDE-CONTINUE.md` is a finished temporary note and stays untracked.

## 2026-12-28 — Claude — added: pages (terms, privacy)

One commit covering all uncommitted work in the checkout. Claude updated the README and wrote this entry. The rest was already in the checkout, and its description comes from the diffs and specs.

- **Pages and blog.** Added `apps/web/app/{privacy,security,posts,[slug]}/`, `apps/web/components/{article,site,site-footer,trust}.tsx`, `apps/web/content.ts` and Markdown under `apps/web/content/`. One post is published. About and the privacy policy with payments are drafts. Added gray-matter, react-markdown and remark-gfm, and trailing slashes in `apps/web/next.config.mjs`.
- **Landing page.** Added sample author reviews, publishing logos, the footer and links that open FAQ answers, in `apps/web/app/{landing,author-reviews,publishing-logos}.tsx`, `style.css` and `apps/web/public/`.
- **Retention.** `backend/jobs/store.py`, `backend/api/main.py` and `backend/workers/` now keep files only for processing. An idle draft lasts 10 minutes. An upload that never starts or a finished EPUB nobody collects lasts 1 minute. Delivery, failure and cancellation delete the server copy at once. Removed the retry route, the `adjustable` flag and `BOOKHIIV_TTL`. Capabilities report `draftIdleSeconds` in place of `retentionSeconds`.
- **Converter.** `apps/web/app/{api,page,reader,result,steps}` and `useBook.ts` hold the finished EPUB, report and preview in the tab. Retries and later changes upload the original again.
- **Docs and tests.** Updated the affected specs, `tests/test_jobs.py` and `examples/{local_web,qualify_jobs,qualify_production,qualify_web}.py`. The README gained an overview, a folder table, font options and deletion behavior, and lost two broken links and an old step name.
- Removed the unused chat image under `.codex-attachments/` at the owner's request.
- **Checks.** The web type check, web build and Ruff lint passed. All local links in the README resolve. Skipped the Python tests, including `tests/test_jobs.py`, and EPUBCheck at the owner's request, so the new retention behavior is untested in this commit. No browser review.
- **Next.** There is no terms page yet, despite the commit name. Add one before any public launch. Replace the sample author reviews with genuine feedback or remove them, and pass the [public launch gate](specs/DEPLOYMENT.md#public-launch-gate) before publishing the security and privacy pages. Fix the old genre designs anchor in `specs/QUALIFICATION.md`.

## 2026-12-27 — Codex — optimized: conversion system

- Combined the seven unpublished commits through `656a0d9` for one push to `main`. The entries below detail Word detection and review, PDF recovery, Book Pages, EPUB packaging, the 78 designs, bundled fonts, the web redesign, live previews and 24-hour retention in `backend/` and `apps/web/`.
- Included the corresponding `examples/`, `tests/`, `tools/`, `specs/`, `README.md`, agent guides and changes under `.agents/skills/` and `.claude/skills/`. Included `Claude outputs/genre-templates-overview.png` and the previously untracked conversion reference `.codex-attachments/**/1000105880.jpg` at the owner's request to include all files. The reference is historical and the current specs govern behavior.
- Verified the remote base, inspected the image and reviewed the file list. Git reported whitespace in imported skills and font files. Left those intact. No new application edits or test runs for this consolidation. Earlier checks and outstanding browser and physical reader reviews are recorded below.

## 2026-12-27 — Codex — Live preview controls and 24-hour retention

- Updated `apps/web/app/{reader,steps,layout,landing,matter}.tsx`, `apps/web/app/style.css`, `apps/web/components/book-page.tsx`, `apps/web/public/reader.html` and `apps/web/reader.ts`. Show preview loading, update and error states, track revisions and keep the current section on design changes. Simplified captions and Book Pages errors, refreshed the toolbar with Geist Mono, unified the paper shadow and backdrop, and enlarged feature headings.
- Changed `backend/jobs/store.py` to default to 24 hours of inactivity and cap longer deadlines on sweep. Updated upload and FAQ wording to explain renewal and deletion.
- Aligned `specs/{DEPLOYMENT,DESIGN-SYSTEM,SECURITY,TESTING,UI-UX-SPEC}.md`, `examples/qualify_web.py` and `tests/test_jobs.py` with the interface and retention changes.
- Web type check and two targeted Redis-backed tests for deadline capping and cookie renewal passed. Skipped full browser qualification and conversions for this local commit. Visual verification of the updated reader remains open.

## 2026-12-27 — Claude — Framed UI, less text and styled tooltips

Interface only. The owner asked for the bordered look of Vercel's landing pages on the homepage and every step, then for less text.

- **Frame.** Added `apps/web/components/frame.tsx`, a hairline frame with corner marks. `app/landing.tsx` and `app/page.tsx` use it for joined cells, and the step bar is its first row with a black line under the current step. The FAQ opens one answer at a time. `components/{workbench,process,section,stages}.tsx` lost their cards, and their rows run the full width of the panel through `--pad`.
- **Cover preview.** `apps/web/reader.ts` reports the cover's proportions and `app/reader.tsx` trims the sheet to them, so an uploaded cover has no white edges. Removed the "Section page" label.
- **Less text.** Added `components/{tag,info,facts,notes}.tsx`. Counts are fact cells, short properties are tags, background help opens from an info button on click and Worth Checking folds into one row with its count. Choices, book pages, chapters and Make Changes are joined rows. Dialogs are square with two joined buttons. Errors, warnings and changes to the manuscript stay visible. Title and Author are marked Required in place of the repeated "(Optional)".
- **Wording.** Details and Convert show "Template:" with the name in a tag, or Formatting or Page Layout with Original. Buttons and headings say Template in place of Design. The homepage keeps "Designs for Your Genre". Rename is now a pencil.
- **Tooltips.** Added `components/ui/tooltip.tsx`. The shared Button shows `title` in it, so no button uses the browser's own tooltip. It also works in full screen.
- Updated `specs/DESIGN-SYSTEM.md`, `specs/UI-UX-SPEC.md` and the affected wording and style checks in `examples/qualify_web.py`.
- **Checks.** The type check and web build passed. Walked synthetic Word and PDF books from upload to download in Chrome during the redesign. After the text changes, repeated it with a PDF, with Format, Details and Download at 1440, 768 and 390 pixels, without sideways overflow or page errors. After the tooltip and Template wording changes, checked Upload to Details only, including five tooltips, keyboard focus, full screen and renaming.
- **Skipped.** No Python suites and no `examples/qualify_web.py` run, because the change is interface only. Not viewed since the redesign: failed and stopped screens, the existing-cover message, and Word or EPUB files after the text changes.
- **Next.** Run the full browser journey before a release. Restart the local API on port 8012, which predates `retentionSeconds`, so the drop zone can show the deletion period. `.codex-attachments/` stays untracked.

## 2026-12-27 — Claude — PDF recovery, page editor, font menu and monochrome UI

One local commit covering the earlier uncommitted Codex work and the final field styling by Claude. It absorbs the temporary Codex working note. The descriptions of earlier work come from the diffs, the specs and that note.

- **PDF.** Added `backend/pdf/{structure,evidence,conversion}.py` and reworked `reflow.py`, `layout.py`, `hyphens.py` and `fixed.py`. Reflow now rebuilds manuscript structure from the PDF, checks headings against tags, bookmarks and printed contents, and compares the result with the extracted lines. A failed comparison rebuilds once from the original lines. If the packaged reflow still fails, automatic repair can publish a checked fixed-layout EPUB. Ambiguous pages stay as pictures without blocking reflow. The CLI and `backend/workers/engine.py` share this path. `backend/chapters.py` offers optional PDF chapter suggestions.
- **Book pages.** `backend/pages.py`, `api/main.py`, `epub.py`, `markup.py` and `model.py` now support dedication, preface, acknowledgments and author biography as well as title and copyright, with styled text, lists, alignment, dividers and safe links. Recognized existing pages can be edited in place. Book Details now changes only package metadata, never printed title pages. Added `apps/web/app/{matter,page-editor}.tsx`, `apps/web/components/ui/switch.tsx` and the ProseMirror packages.
- **Fonts and templates.** Added 21 bundled families with licenses, for 48 in total, through `tools/update_fonts.py`. The font menu groups families and shows each in its own typeface. Reworded the descriptions of all 78 templates and regenerated `apps/web/app/templates.json`.
- **Web app.** Rewrote visitor copy, storage and deletion details, warnings and error messages in the web app and backend. Capabilities now report `retentionSeconds`. Replacing a finished EPUB asks once, with Keep Editing, Download Current EPUB and Replace EPUB. Selections and confirmation buttons are black and gray, and the red button variant is gone.
- **Field focus.** Text boxes, dropdowns, font menus and the page editor now match a chosen card in use, with a thin black border, light gray fill and no halo. Errors keep a red border and halo. An open dropdown keeps the style under the pointer. Changed `apps/web/components/ui/{input,native-select}.tsx` and `apps/web/app/{style.css,fonts.tsx,page-editor.tsx}`. This closes the open item in the Codex note.
- Updated `README.md`, the affected specs, tests and `examples/qualify_{web,staging}.py`. Ruff reformatted the last two.
- **Checks.** All 554 collected tests passed, run in parallel groups with EPUBCheck 5.4.0, Java, Redis, Caddy and Chromium available. Ruff lint and format, the type check and the web build passed. Checked field focus in Chromium with simulated data at 1440 and 390 pixels. Codex had checked the five steps, all five confirmation actions, cancellation, download retry and keyboard focus the same way.
- **Skipped.** The full `examples/qualify_web.py` journey was last run at 00:41 on 2026-12-27, before later page, copy and UI changes, and was not repeated. No physical readers, real manuscripts, public deployment or push.
- **Next.** Run the full browser journey before a release. `.codex-attachments/` holds a chat image and stays untracked.

## 2026-12-26 — Codex — Genre dividers, typography and preview cleanup

- Updated all 78 designs in `backend/templates/` to version 3 with original SVG dividers, revised descriptions and new preview images. Refined chapter typography, spacing, narrow titles and scene transitions to distinguish genres even without a subtitle. Preserved the author's scene markers.
- Updated `backend/epub.py`, `backend/workers/engine.py`, `backend/api/main.py` and `examples/template_samples.py` to package and check the selected divider, embed it in previews and avoid duplicate design CSS. Regenerated `apps/web/app/templates.json` and `apps/web/public/samples/`.
- In `apps/web/app/landing.tsx` and `steps.tsx`, removed the showcase and selected-template captions, adjusted button spacing, simplified the design count and alphabetized the genre menu while preserving selection order internally. Updated the formatting, UI and testing specs and extended `tests/test_phases.py` and `tests/test_google_fonts.py`.
- Passed 220 targeted tests, Ruff checks, the web build and content comparison and EPUBCheck 5.4.0 on all 78 synthetic sample books. Checked all 78 rendered openings and narrow titles in Chrome, switched among Vacancy, Signal and Blackwood in the local reader and verified the downloaded Blackwood divider. The visual audit and temporary books remain under ignored `out/genre-audit/`.
- Skipped the full suite because the changes concern templates and previews. Physical reader and background-suppression checks remain open. Local commit only.

## 2026-12-26 — Claude — 78 genre designs and handoff rule

- Expanded `backend/templates/` from 30 designs in 5 genres to 78 in 13, six per genre. Added Gothic and Horror, Historical Fiction, Young Adult, Children’s Fiction, Biography and Memoir, History and Politics, Self-Help and Business, and Poetry to `GENRES` in `backend/epub.py`. The owner asked for layouts based on Penguin Random House previews. The designs follow layout conventions only, with no copied artwork, logos, text or title lettering. References are listed in `specs/FORMATTING-ENGINE.md`.
- Moved the 30 earlier designs to version 2. Each now carries one typeface, rule, ornament or frame through its title, contents and part pages. Prologues, epilogues and other matter open like chapters. Updated copyright, dedication and epigraph spacing in `genre.css`, and `backend/google_fonts.py` so the publisher and scene break follow the body font choice. Rendered all `preview.png` files again.
- Fixed `backend/stylesheet.py`, which did not skip CSS comments. A comma in a comment could leave an unclosed comment after pruning and drop the rest of a book's stylesheet (EPUBCheck CSS-008). Added `test_stylesheet_ignores_comments` in `tests/test_markup.py`.
- Added a synthetic sample story for each new genre in `examples/template_samples.py` and regenerated `apps/web/app/templates.json` and `apps/web/public/samples/`. `apps/web/app/landing.tsx` now counts designs from the catalog. The landing showcase still has five genres.
- Changed the handoff rule in `AGENTS.md`, `CLAUDE.md` and this file at the owner's request. Add one combined entry only before a local commit, and commit only when asked. Updated `README.md` and the formatting, qualification, roadmap and UI specs.
- Verification passed. Ran the phase, draft, AI, page, font, engine, markup, chapter, EPUB source and Word element, opening, layout, structure and style tests. A synthetic book in each of the 78 designs passed content comparison and EPUBCheck. Passed Ruff lint and format, the type check and the web build. Converted one synthetic book in the browser with Manor, then another with Reliquary after the final build. Reviewed the main page types in contact sheets for the designs.
- Skipped the PDF, job, layout, Word chapter, pattern, review and simplify test files, public deployment and checks on reading devices. No push.
- Known limits: the previews show opening pages only, so epilogue styles are inferred from introductions and chapters. Two Word detection problems seen in a synthetic book remain open. A “Part One” line in Part Number style stayed at the end of the prologue instead of joining its part title, and a typed “Epilogue” contents entry became its own section.

## 2026-12-26 — Codex — Local main commit

- Grouped the Word detection, chapter review, benchmark, tests and documentation described below with the shared `AGENTS.md`, `CLAUDE.md` and `HANDOFF.md` workflow in one local `main` commit. Generated reports under `out/` remain excluded. No push or deployment.
- Checked the branch, staged paths and Git whitespace. The only new edit for this commit was this handoff entry, so the earlier test results still apply.

## 2026-12-26 — Codex — Manuscript patterns and accuracy benchmark

- Added `backend/word_patterns.py` and connected it in `backend/word_structure.py`. Compare book-wide typography, ordered contents and existing chapter starts. Allow small drift around a dominant style. Skip subordinate TOC 2–9 entries. Calibration revealed false positives on short subsections, so compare the span of prose with typical chapters and distinguish repeated display lines in structured books. Keep existing roles, manual overrides and original runs. Preserve formatting bypasses template inference.
- Added checks for contents mismatches, chapter numbering, heading depth and style, body indents, short chapters, author placement and consecutive breaks. `backend/model.py` and `backend/word_layout.py` record extra manual breaks. `backend/workers/engine.py` and `backend/epub.py` expose findings in analysis and template QA.
- Fitted `backend/word_calibration.json` on 100 synthetic calibration books. `backend/word_review.py` and `backend/chapters.py` provide separate role and candidate estimates, evidence and recommended actions. `apps/web/app/api.ts`, `steps.tsx` and `useBook.ts` show recommendations with reasons, keep suggestions unchecked until accepted, allow renaming and retain the empty notice for generic API-only guesses.
- Added `examples/word_cases.py` and `examples/word_benchmark.py` with separate seeded splits and a control that disables the new chapter promotions. Added short subsection negatives and challenge layouts with tabbed contents, quoted openings and one-point heading drift. Check source bytes, reference lines, ordered IDs and runs. Report per-role, grouped, chapter, metadata, calibration and whole-book results. Support authorized private DOC/DOCX references outside version control.
- Added `tests/test_word_patterns.py` for patterns, subordinate and ambiguous contents, anomalies, thresholds, overrides, metrics and private annotation checks. Added `test_word_chapter_recommendations` in `tests/test_jobs.py` for warnings, suggestions, accepting and renaming one chapter and EPUB navigation. Updated `README.md` and the formatting, AI, API, Book JSON, UI, testing, roadmap and qualification specs in `specs/`. [WORD-BENCHMARK.md](specs/WORD-BENCHMARK.md) gives reproducible commands and results.
- Passed 67 focused Word and job tests including EPUBCheck and DOC upload. A final 10-test run passed, overlapping seven of those cases, for 70 distinct tests. Passed Ruff lint and format, Git whitespace, documentation links and JSON examples, web build and type check. Chromium qualification and a separate 390/1440-pixel review check passed. The downloaded navigation contained “Low Tide” and omitted the unchecked chapter. The qualification log included nonfatal Windows connection resets during disconnects.
- Reproduced the calibration counts and verified both 100-book evaluation runs against the reference text. See ignored `out/word-patterns/control.json` and `final.json`. Role macro F1 rose from 89.54% to 91.15%, chapter starts from 335 to 459 of 549 with zero extra starts, exact chapter lists from 45 to 80 and fully matched books from 35 to 66. No unexplained line or run changes in these fixtures.
- Open work includes the 95% macro F1 target, mixed-level memoir contents, out-of-order academic contents, ambiguous subsection roles and independent evaluation on human-labeled, authorized books. The synthetic benchmark covers 19 reference roles and measures structure before rendering. No private corpus was supplied. No unrelated full suite, public deployment or hardware checks for this local change. No commit or push.

## 2026-12-26 — Codex — Title-page and chapter one-liners

- Added a reviewable `tagline` between subtitle and author in `backend/model.py`, `backend/word_styles.py` and `backend/word_review.py`. Centered it in `backend/templates/genre.css` and recognized it as front matter in `backend/epub_source.py`.
- Updated `backend/word_structure.py` to read the four title-page lines together and reserve a supported chapter subtitle before inferring other chapter starts. Keep source text, ordinary opening sentences, legal notices, explicit headings and page boundaries. Repeated chapter title and subtitle pairs help avoid treating the next chapter title as an author.
- Added `tests/test_word_openings.py`, expanded `tests/test_word_elements.py` to 43 categories and formatted the changes with Ruff. Updated the examples and contracts in `specs/FORMATTING-ENGINE.md`, `specs/BOOK-SCHEMA.md` and `specs/TESTING.md`.
- Verification passed. Three initial cases reproduced detection gaps. The broader run started before the final repeated-pair fix and passed 69 tests. The focused run with the fix passed 35 overlapping tests including EPUBCheck. Verified ordered content, role classes and navigation for styled and plain synthetic openings in all 30 presets (60 exports). Ruff and Git whitespace checks passed.
- No deployment or whole-app QA for this formatting change. One line means one short paragraph that can wrap in the reader. Inference remains heuristic for unstyled manuscripts. No pending implementation steps.

## 2026-12-26 — Codex — Word manuscript detection

- Kept one DOCX parser for both uploads. `tools/ReadDoc.java` and `backend/word.py` carry DOC outline levels, supported paragraph names and resolved formatting through temporary DOCX normalization. Original DOC character style names may be unavailable.
- Centralized Word mappings in `backend/word_styles.py`. Updated `backend/model.py`, `backend/word.py` and `backend/markup.py` to retain source names alongside resolved styles, handle inherited and translated built-ins, outline resets, nested numbering, direct overrides, inline fonts and missing default styles. Keep quotes, list items and cited works out of chapter guesses.
- Updated `backend/word_chapters.py`, `backend/word_structure.py`, `backend/word_elements.py` and `backend/word_review.py` for abbreviated and two-line chapter labels, chapter subtitles, sentence-case titles before dialogue and review evidence. Guard against prose references, skipped or adjacent numbers and weak title patterns in already structured books. `backend/ai/engine.py` uses explicit style evidence and excludes recognized titles, lists and references from suggestions.
- Added `tests/test_word_styles.py` and updated the formatting, pipelines, Book JSON, AI and testing specs in `specs/`. Five initial synthetic cases reproduced failures before the fixes.
- Verification passed. The expanded Word regression run passed 126 tests including EPUBCheck, DOC upload and chapter choices in both modes. After the final missing-default-style fix, 25 focused tests passed, including the new regression, legacy DOC fixtures and both gallery EPUBCheck cases. These runs overlap. Two synthetic DOCX books also passed content and navigation comparisons across all 30 presets (60 exports). The raw Fiction Saga sample passed EPUBCheck separately. Ruff lint and format, the Book JSON example and Git whitespace checks passed.
- No release or browser QA performed for this backend change. Detection is heuristic. Check inferred boundaries on real manuscripts before publication. Changes remain local. No pending implementation steps.

## 2026-12-26 — Codex — Shared instructions

- Updated `AGENTS.md` to coordinate alternating sessions, preserve existing work and require a handoff for every change.
- Created `CLAUDE.md` to import the same guide for Claude.
- Created `HANDOFF.md` so both agents can pick up where the previous session ended.
- Checked the starting Git state. The checkout was clean on `main` at `d5624b6` (genre designs, bundled fonts and web app redesign), one commit ahead of the local `origin/main` reference. Skipped tests, conversions and EPUBCheck because only documentation changed.
- Next session can start with the user's next task. No application changes are pending from this setup.
