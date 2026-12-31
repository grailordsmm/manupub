# Manupub handoff

Claude and Codex take turns in this checkout. Follow the [shared workflow](AGENTS.md#shared-workflow-for-claude-and-codex). Before each local commit, add one entry covering its changes directly below this paragraph. Uncommitted changes need no entry.

## 2026-12-31 — Claude — added: dark theme, About page, logo menu and new footer

Interface work that was already uncommitted when this session began, described here from its diff and committed at the owner's request.

- **Dark theme.** `apps/web/components/theme.tsx` adds a System, Light and Dark switcher to the header and footer. The choice stays in local storage, and a script in `app/layout.tsx` applies it before the first paint. `app/style.css` has the dark values. Book pages have the class `paper` and stay light.
- **About page.** `app/about/page.tsx` replaces the draft `content/pages/about.md`, with four logos in `public/stack`. `content.ts` reserves the address.
- **Logo and footer.** `components/logo.tsx` adds a right-click menu to copy or download the logo. The footer gains the logo, the switcher, an About link and `components/made-with-love.tsx`, which names one country after another.
- **Steps.** The header and footer now show during conversion, with footer links in a new tab. Keep My Formatting comes first and is the default when the book supports it (`app/useBook.ts`). The left column no longer scrolls by itself (`components/workbench.tsx`, `components/process.tsx`).
- **Smaller changes.** Animated format icons in the drop zone, DOCX in place of DOC, rounded dialogs and smooth scrolling to sections.
- **Docs and script.** Updated the design, UI, product, development and testing specs and `examples/qualify_web.py`, which this session only reformatted.
- **Checks.** The web build with its type check, Ruff and its format check passed. In Chrome at 390 and 1440 pixels, the exported About page showed the dark theme, footer links and logo menu without sideways overflow.
- **Skipped.** The updated `examples/qualify_web.py`, the conversion steps in a browser, the Python suites, Safari, Firefox and real phones.
- **Remaining.** One reload at 390 pixels lost the dark theme with React error 418. It did not recur in 116 further runs, so the cause is unknown. The privacy page does not mention the theme choice kept in local storage. Run the browser qualification script.

## 2026-12-31 — Claude — fixed: poems, drop caps, Word spacing and pictures

At the owner's request, the conversion and formatting engines were audited with synthetic files, and the problems found were fixed.

- **Poems.** The new `backend/verse.py` recognizes poems for Word (`word_structure.py`) and PDF (`pdf/structure.py`, `pdf/reflow.py`). Templates set each stanza in one paragraph. In a book made mostly of poems, their titles become chapters. A missed poem is preferred to a list or address read as one.
- **Dropped initials.** They return to their word in Word (`word.py`) and PDF (`pdf/layout.py`, `pdf/hyphens.py`). In PDFs they used to turn into pictures.
- **Preserve.** `word.py` and `markup.py` now follow the document's default, contextual and automatic spacing, scale lengths on large text, keep light headings light and choose a fallback family by the kind of font.
- **Pictures and tables.** `word_simplify.py`, `word.py`, `epub.py` and the preview in `workers/engine.py` keep the displayed width, side and crop of pictures and add no borders to tables without them. `model.py` has two optional block fields for this, `widthPt` and `borderless`.
- **Samples.** All 78 files in `apps/web/public/samples` were regenerated. Each gained the one `overflow-wrap` line that the engine already produced.
- **Docs and tests.** Updated the formatting, pipeline, Book JSON, testing and qualification specs. Added `tests/test_formatting_audit.py`.
- **Checks.** In 28 test files, 660 tests passed, 1 was skipped and 1 failed. The failure was the outdated samples, which also failed before the audit. Its test passed after they were regenerated, and the other files were not rerun. The Word benchmark is unchanged at 549 of 549 chapters. EPUBCheck passed 22 books made from the Word stress files, built just before the last verse rule. Ruff and its format check passed.
- **Skipped.** `test_qualification_stack`, `test_production_report`, the web build and the browser and staging qualification scripts. No real manuscript or physical reader was tried.
- **Remaining.** Try authorized real manuscripts. Short unpunctuated poems can stay ordinary paragraphs, the synthetic two-column PDF still becomes page pictures, and highlighting is not kept. The unfinished web changes in this checkout belong to other work and are not in this commit.

## 2026-12-30 — Claude — updated: logo shape, page curl animation and favicon

At the owner's request, the logo and every icon have a new shape.

- **Shape.** `apps/web/public/{logo,logo-dark}.svg` and `apps/web/app/{icon.svg,favicon.ico,apple-icon.png}` use a superellipse, matched to the outline of the 2021 Xiaomi logo that the owner chose as the reference. The top right corner is a page curl with a round tip in flat gray, without gradients or shadows.
- **Animation.** In both header logos the corner curls in while the “m” draws, stays curled and flattens as the “m” leaves. A mask cuts the page along the curl. The icons are still.
- **Favicon.** The white outline is gone. The owner accepts that the black mark is harder to see on dark tabs in browsers that report a light scheme.
- **Docs.** Updated the logo row in `specs/DESIGN-SYSTEM.md`.
- **Checks.** The web build with its type check passed. The local app served all five files unchanged. Frames of both logos and the animation in the page header were inspected in Chrome.
- **Skipped.** All test suites and the browser qualification script, because this is a styling change. Safari and Firefox were not tried.
- **Remaining.** Check that the header logo stays still with animation effects turned off in the operating system. The SVG file alone does, but the header logo kept moving under Chrome's emulated setting.

## 2026-12-30 — Claude — fixed: live preview design, proxy error log and company name

- **Company name.** The owner confirmed the operator is Manupub LLC. Updated `apps/web/app/{privacy,terms}/page.tsx` and both drafts in `apps/web/content/pages`. This replaces the “Kept” note in the entry below.
- **Live preview.** `/api/style` in `backend/api/main.py` failed for every Word book, because the list number rule added to `backend/epub.py` asks the book for its blocks. The route now supplies them. The extra rule matches nothing in a book without masked list numbers.
- **Error log.** `handle_errors` in `deploy/Caddyfile` made Caddy stop logging failed API requests as errors. The not-found page now comes from a file check instead, still with status 404 and the usual headers.
- **Checks.** `test_jobs` gave 50 passed and `test_qualification_stack` 2 passed, with Caddy on PATH. The second now also covers the not-found page, folders and the redirect to a trailing slash. The web build with its type check, Ruff and its format check passed.
- **Skipped.** The other suites, because the change does not reach them, and the browser and staging qualification scripts.
- **Remaining.** Confirm that contact@, privacy@ and security@manupub.com receive mail. Rename the local folder and point `.venv/pyvenv.cfg` to it.

## 2026-12-30 — Claude — renamed: BookHiiv to Manupub

At the owner's request, the product is now Manupub, with lowercase `manupub` only in code, addresses and the logo. The new domain is manupub.com.

- **Text.** Pages, page titles, specs, README, AGENTS, CLAUDE and the title of this file. Email addresses in the site and specs moved to manupub.com. Earlier entries here keep the old name.
- **Code.** Every `BOOKHIIV_*` setting is now `MANUPUB_*`, with no fallback to the old names. `X-BookHiiv-IP` is `X-Manupub-IP`. The queues, the `.manupub` job marker, the sandbox profile names, the source reference for added pages and the web package name changed too. Cookies and Redis keys use `mp` instead of `bh`. The privacy page lists the new cookie names. Both legal pages are dated December 30, 2026.
- **Removed.** `apps/web/public/bookhiiv.svg`, the old mark, which nothing used.
- **Kept.** “BookHiiv LLC” in the terms and privacy policy, including both drafts, because it names the legal operator. Change it once the company itself is renamed.
- **Local setup.** Restart any running local server. Books and cookies from before the rename are not recognized. Rename the settings in any private environment file. `.tools/env.ps1` is already updated. Rebuild a prepared staging runtime.
- **Checks.** The web build with its type check, Ruff and its format check passed. The job, AI, PDF, EPUB source, page, markup, engine, draft, layout, Google Fonts, production report and qualification stack tests gave 468 passed, 1 skipped and 2 failed. Both failures also occur on the commit before the rename: `test_configure_previews_and_covers` (a stub without `blocks` reaches `backend/epub.py`) and `test_proxy_failure_omits_request` (Caddy writes no `http.log.error` line). The previous entry reports the second as skipped, because Caddy was not on PATH.
- **Skipped.** The Word, chapter, phase and conversion fidelity tests, the browser and staging qualification scripts and the AppContainer sandbox.
- **Remaining.** Fix the two failing tests. Confirm that contact@, privacy@ and security@manupub.com receive mail. Decide on the company name.

## 2026-12-30 — Claude — added: manupub logo, favicon, not-found page and one-row footer

Interface work that was already uncommitted when this session began, described here from its diff.

- **Logo and icons.** `apps/web/public/{logo,logo-dark}.svg` and `apps/web/app/{icon.svg,favicon.ico,apple-icon.png}` add the manupub logo with its self-drawing “m” and the favicon. `components/site.tsx` uses them, and `style.css` drops the old swinging mark and adds a `dark` variant. No dark theme ships.
- **Footer.** `components/site-footer.tsx` is one row of six page links, the same everywhere. The section links and Back to top are gone, along with the `#top` anchors in `app/page.tsx` and `site.tsx`.
- **Not-found page.** `app/not-found.tsx` exports to `404.html`. `deploy/Caddyfile` serves it with status 404 and the usual headers, and no longer answers `/favicon.ico` with an empty response. `backend/api/main.py` drops the same empty response.
- **Pages.** The blog opens with its title and a sentence. The buttons and side cards on the privacy, security, terms and guideline pages match the landing page. `formatting-guidelines.md` uses curly apostrophes.
- **Docs and scripts.** Updated `specs/{DESIGN-SYSTEM,TESTING,UI-UX-SPEC}.md`, `examples/qualify_web.py` and `tests/test_qualification_stack.py`.
- **Checks.** The web build with its type check and Ruff passed. `test_qualification_stack` gave 1 passed and 1 skipped. The pages were not opened in a browser in this session.
- **Skipped.** The other test suites and `examples/qualify_web.py`.
- **Next.** Rename the rest of BookHiiv to Manupub in a separate commit.

## 2026-12-29 — Claude — updated: Python requirements and PDF support in Windows staging

Two sessions worked on this commit: one on the requirements, one on the staging runtime.

- **Requirements.** `requirements.txt` now lists only what the app runs on. Removed Jinja2 and MarkupSafe, which nothing uses. Moved pytest, ruff, iniconfig, pluggy, packaging, Pygments and colorama to `requirements-qa.txt`, which still includes the runtime list. Install that file for development.
- **Staging runtime.** `tools/staging_runtime.py` copied no PDF or OCR libraries, so the isolated converter could not load `docling_parse`. It now copies them with their dependencies and the OCR language data. It also loads every native file once, because Windows can hold each new one for about 25 seconds.
- **EPUBCheck in the sandbox.** Every book with a picture failed there, because Java's temporary file call is blocked. The new `tools/sandbox_checker.py` redirects that one call in the runtime's own copy of EPUBCheck. Its checks are unchanged. Preparing a runtime now needs `javac` on PATH.
- **PDF engine.** `backend/pdf/fixed.py` uses the shared `scratch` helper, because the sandbox could not open its temporary folder. `backend/pdf/source.py` reports PDFs with AES encryption as locked instead of crashing.
- **Probe and docs.** `examples/isolation_probe.py` covers OCR and both PDF editions, and `examples/production_report.py` accepts its new timing. Updated `specs/{DEPLOYMENT,DEVELOPMENT}.md`.
- **Requirements checks.** In an environment built from `requirements.txt` alone, every backend module imported. tesserocr hung for over a minute from that new folder but loaded there from the existing files, so the package set is not the cause. All 637 tests were collected. Ruff passed on the combined changes.
- **Staging checks.** The staging session reported these, and they were not repeated before the commit. Text, scanned and illustrated PDFs and Word files with and without a picture converted in the sandbox and passed EPUBCheck. The isolation probe passed with a 450 MB peak. `examples.qualify_staging` passed with Word. `test_pdf`, `test_advanced_fixed` and `test_production_report` gave 56 passed and 1 skipped.
- **Skipped.** The full test suite and `examples.qualify_production`.
- **Remaining.** The staging API still accepts only DOCX and EPUB. Before it accepts PDF, decide on the limit of 120 CPU seconds per job: a 12-page scan used 37, so dense scans beyond roughly 40 pages may exceed it. The installed packages that no requirements file pins, mostly brought in by docling-parse, can change between installs.

## 2026-12-29 — Claude — added: fixed layout engine (combined history)

- **Combined commits.** At the owner's request, this commit replaces the five before it, from “optimized: formatting guidelines page, simpler Details” to “updated: agent skills”. Their entries stay below. No other file changed. The merged local branch `backup/bookhiiv-98a4e16` was deleted at the owner's request.
- **Checks.** The combined files match the last of the five commits apart from this entry. A search of the outgoing changes for common key formats found no credentials. No tests were rerun, because no code changed.

## 2026-12-29 — Claude — updated: agent skills

- **Skills.** `.agents/skills` and `.claude/skills` hold the changes that were already in the checkout. They update the installed Better Auth, Corey Haines, GitHub, Matt Pocock and Vercel skills, add more marketing and engineering skills, and remove files the new versions renamed or dropped. No app code changed.
- **Checks.** A search for common API key and private key formats in the new and changed files found nothing. The skill contents were not reviewed or run.

## 2026-12-29 — Claude — added: terms page, How It Works and one type scale

One commit for the interface work since the guidelines redesign. Part of it was already uncommitted when this session began and is described here from its diff.

- **Type scale.** `apps/web/app/style.css` replaces the size-named classes with roles such as `type-title` and `type-label`, and turns off the other Tailwind sizes, so text-xs, text-lg and larger have no effect. Pages and components under `apps/web/app` and `apps/web/components` use the roles. The smallest interface text is now 14 pixels, including the reader label and toolbar.
- **Homepage.** `landing.tsx`, `page.tsx`, `author-reviews.tsx` and `publishing-logos.tsx` in `apps/web/app` align the hero divider with the thirds from 1,024 pixels, use Select File for both buttons, add a hidden Features heading, put file icons beside the formats and center section titles on their first row. The owner replaced Google Play Books with Barnes & Noble. `apps/web/public/publishing/barnes-noble.svg` comes from Wikimedia Commons, recolored black.
- **Earlier uncommitted work.** Added `apps/web/app/how-it-works.tsx`, the terms at `apps/web/app/terms/page.tsx` with a footer link, and an unpublished Markdown draft in `apps/web/content/pages/terms.md`. Removed the Worth Checking notes and `components/notes.tsx`. `api.ts`, `steps.tsx` and `result.tsx` show only changes to the book. Dialogs in `confirm.tsx` and `ui/alert-dialog.tsx` are larger and take focus themselves. Clear Book became Delete Book. Field labels in `form-field.tsx` and `page-editor.tsx` no longer react to the pointer.
- **Docs and scripts.** Updated `specs/{DEPLOYMENT,DESIGN-SYSTEM,DEVELOPMENT,UI-UX-SPEC}.md` and `examples/{qualify_web,qualify_staging}.py`.
- **Checks.** The web build with its type check passed, and Ruff passed on both scripts. The homepage was measured at five widths from 320 or 390 to 1440 pixels without sideways scrolling. The Format step and its preview opened in Chrome with `out/sample.docx`. The security, privacy, guidelines and blog post pages were viewed on desktop.
- **Skipped.** The test suites and both qualification scripts, because only the interface changed. Details, Convert and Download were not opened after the type change.
- **Remaining.** Before public launch, replace or remove the made-up reviews, check each store's rules for its logo, and confirm that contact@bookhiiv.com receives mail. The preview stayed on Opening Preview in the Claude app's built-in browser but opened in Chrome. The cause is unknown. Run `examples/qualify_web.py` before the next release.

## 2026-12-29 — Codex — added: automatic fixed-layout PDF conversion

- **Engine.** `backend/pdf/{advanced,layers,panels,fixed,conversion}.py` and `requirements{,-qa}.txt` move PDFium into the worker runtime. Inspect each PDF for usable text, permitted fonts, artwork, facing pages and comic gutters. Preserve paint order and page geometry, include a complete cover and bookmarks, and add script-free panel zoom. Keep difficult pages as images. Retry an image edition if no benefits survive or the layered package exceeds its budget. Failed reflow retains the original image recovery route.
- **App.** `backend/workers/{engine,runner}.py` save and verify the analysis, keep the preview image-only and report the actual engine. `apps/web/app/{api.ts,landing.tsx,steps.tsx,result.tsx}` explain fixed pages and surface what survived conversion without adding settings.
- **Evidence.** `tests/{test_advanced_fixed,test_jobs,test_pdf}.py` and `specs/{API-SPEC,CONVERSION-PIPELINES,DEVELOPMENT,PRODUCT-SPEC,QUALIFICATION,ROADMAP,TECH-STACK,TESTING,UI-UX-SPEC}.md` cover automatic selection, export, fallback, the CLI example and reader limits.
- **Checks.** 81 targeted tests passed locally with EPUBCheck 5.4.0, disposable Redis, real workers and Chrome. The built site completed the illustrated PDF flow without engine choices. Checked 390 and 1440 px widths, download integrity, layer rendering and zoom. The web build, TypeScript, targeted Ruff and whitespace checks passed. Tests ran in the working checkout with separate UI edits present.
- **Remaining.** Synthetic books only. Physical readers, retailer previews, publisher manuscripts and production hosting remain unverified. Unrelated web and skill changes stay outside this commit.

## 2026-12-29 — Codex — optimized: Word heading priority and EPUB reflow

Phases 22–25 covered the initial manuscript audit, Word fixes, two unseen books and a repeat of the fantasy case against the downloaded app export. Private manuscripts, comparison files and reader screenshots remain outside Git.

- **Word structure.** `backend/word.py` and the new `backend/word_priority.py` resolve conflicting outlines before splitting the book. A separate opening page can supply title, subtitle and author. Consecutive chapter numbers with supporting layout or heading evidence outrank stray levels. Keep prose and scene breaks out of navigation and nest appendix entries. `backend/{chapters,word_patterns,word_structure}.py` recover mixed heading series, retain genuine nested numbers, carry named front and back sections into Keep, and handle time shifts, copyright continuations and ISBN labels.
- **EPUB and schema.** `backend/{model,word,markup,epub}.py` preserve decimal list prefixes and real notes, ignore empty automatic note placeholders, mark title pages despite leading blanks and omit unlinked empty opening files. Reader CSS limits excessive blank space, wraps oversized text, bounds indents and centers space-padded headings in Keep.
- **Evidence.** Added synthetic regressions in `tests/test_word_reflow.py`. Updated `specs/{BOOK-SCHEMA,FORMATTING-ENGINE,QUALIFICATION,ROADMAP}.md` with list masks, detection rules, separate baselines and results. Phase 23 reached 20/20 and 27/27 linked destinations in both modes. Phase 24 exposed five misplaced chapters on an unseen manuscript.
- **Checks.** Phase 25 passed 91 Word and chapter tests. Worker previews and both new exports showed a separate title page, all ten chapters and one appendix. Expedition and Keep passed EPUBCheck 5.4.0 without repairs. All 8,556 nonempty paragraphs matched in order per export. EPUB.js followed 72/72 links and showed no measured text overflow at 390 or 768 px or with enlarged phone text. Ruff and Git whitespace checks passed.
- **Remaining.** Phase 25 focused on the reported Word failure, so hosted upload, physical readers, other books and the full benchmark were not rerun. Poetry formatting and independent human-labeled evaluation remain open. The owner deferred AI. Keep external processing off and avoid new formatting warnings.

## 2026-12-29 — Claude — optimized: formatting guidelines page, simpler Details

One commit for the guidelines redesign and the removal of three review controls. The conversion engine did not change, and the site header and footer were left alone at the owner's request.

- **Guide layout.** Added `apps/web/components/{guide,contents,markdown,manuscript-pages}.tsx`. A page with `guide: true` gets a split opening with a tip card, a menu that marks the current section, joined columns, numbered rules and sample manuscript sheets. `apps/web/content.ts` reads the new details and `apps/web/app/[slug]/page.tsx` picks the layout. The patterns follow Vercel's product, pricing and docs pages.
- **Shared Markdown.** `apps/web/components/article.tsx` and `apps/web/app/style.css` give posts and pages lighter tables, headings that link to themselves and checklists to tick. Ticks are not saved.
- **Guidelines text.** `apps/web/content/pages/formatting-guidelines.md` opens with an Important card about Heading 1. Each of the three manuscript types starts with the option to choose. Fully Formatted now recommends Keep My Formatting. Authors with a missing chapter are told to fix it in Word and upload again.
- **Details step.** Removed Review paragraph roles, Compare your file with the eBook and Show other possible headings from `apps/web/app/steps.tsx`, because authors prepare their manuscript with the guidelines. Weaker heading matches show only when nothing was detected or suggested. `api.ts` and `useBook.ts` no longer send `wordOverrides`. The API and engine still accept it. Do not bring the panel back without the owner's agreement.
- **Docs and checks.** Updated `specs/{DESIGN-SYSTEM,DEVELOPMENT,UI-UX-SPEC}.md` and removed the panel's steps from `examples/qualify_web.py`.
- **Checks.** The web build passed after the last edit. The type check passed after the Details change, and later edits were type checked by the build. Ruff passed on `qualify_web.py`. The guidelines page was checked in a browser at 375, 768 and 1440 pixels, and later wording edits at desktop width only. The synthetic `out/sample.docx` went through Details and converted on the local site.
- **Skipped.** The test suites and the full `examples/qualify_web.py` journey, because only the interface and content changed. The fallback list for books without detected chapters was not tried.
- **Next.** Run `examples/qualify_web.py` before the next release.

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
