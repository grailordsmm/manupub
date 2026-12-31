# Local conversion qualification · 2026-12-21

The scope is trusted local manuscript conversion and repair. This milestone makes no claim about production capacity, retailer acceptance or exact appearance on physical devices.

| Phase | Evidence |
|---|---|
| 0 | [Pinned Python environment](../requirements.txt), [POI lock](../tools/poi.json), engine comparison and benchmark below |
| 1 | [Book JSON](../backend/model.py) enforces version, block shapes, ordered hierarchy, dimensions, style and resource references. Image bytes remain private sidecars. Book.restore checks their hashes. |
| 2 | [Word adapter](../backend/word.py) and [Java DOC reader](../tools/ReadDoc.java) checked against independently written text, order, mark and chapter expectations for raw and styled Word files. Both binary fixtures use the same two paragraphs as their DOCX equivalents. |
| 3 | User approved Classic, Modern and Elegant. On 2026-12-24 the owner replaced them with the [genre designs](FORMATTING-ENGINE.md#genre-designs-version-3). Results below that name them describe the earlier designs. Recommendations use local structure rules. |
| 4 | [Rich fixture](../tests/test_phases.py) covers verse spaces, line breaks, styled links, notes and returns, image and caption, table cells, heading hierarchy, multilingual text, quotes and lists. [Prose tests](../tests/test_engine.py) reject altered text or missing emphasis. |
| 5 | [Builder](../backend/epub.py) emits EPUB 3. EPUBCheck 5.4.0 passed for all three templates and preserve. Independent TOC and spine parse plus link clicks in Chromium at 390 and 768 px checked the sample. |
| 6 | [Repair tests](../tests/test_phases.py) exercise native EPUB 2 NCX and EPUB 3 navigation, missing mimetype, incorrect media type and missing image declaration. Clean copies retain identical bytes. Unresolved links block publication. |
| 7 | [Word interpretation](#phase-7--word-interpretation) evaluated on English fixtures. |
| 8 | [PDF](#phase-8--pdf) evaluated separately for reflow and fixed pages. |

## Engine and license decisions

- Keep the custom lxml and zipfile builder. EbookLib 0.21 read the two spine entries and two TOC links on every design. Its default read/write round trip changed chapter XHTML on all four. Rechecking the rewritten Classic file produced OPF-049 and RSC-005 errors and RSC-017 warning. This experiment applies only to that round trip. Use EbookLib (AGPL-3.0-or-later) only in optional QA.
- User selected [Apache POI](https://poi.apache.org/legal.html) 6.0.1 (Apache-2.0) for legacy binary Word import. The Java reader uses HWPF directly. No LibreOffice launch, desktop automation or printer lookup. Keep third-party NOTICE files with any distributed components.
- Python package metadata identifies python-docx and Pydantic as MIT, lxml as BSD-3-Clause and Pillow as MIT-CMU. Use [EPUBCheck](https://github.com/w3c/epubcheck) as a separately installed BSD-3-Clause tool. Retain its bundled third-party notices. These are development dependency decisions. Review the exact Java distribution, transitive notices, container and hosting obligations before public deployment.

## Measured behavior

[Qualification runner](../examples/qualify.py) generated 25 chapters and 1,000 paragraphs. Extraction, EPUB building and comparison took 1.30 seconds with 3,481,919 peak Python-traced bytes after caching repeated style lookups. The first measurement took 24.83 seconds. The benchmark excludes Java, browser, OS and other native allocations. Small approved samples took 4.68–5.83 seconds each including validation while tests ran concurrently. These single-host observations are not service thresholds.

## Supported boundaries

- DOC supports binary Word 97–2003 prose, links, lists, tables, pictures and tracked changes. Request DOCX for footnotes, endnotes or protected files. The two synthetic DOC fixtures were generated before switching adapters. Tests only read them.
- DOCX supports ordinary text, simple lists and tables, standalone inline images and common note and link structures. Floating pictures, merged cells, nested numbering, revisions, equations and text boxes convert to simpler forms with a warning. Review them in the preview. Long or ambiguous chapter titles can require correction. Font requests use reader fallbacks. No font embedding or guarantee of print fidelity.
- Native repair supports one unencrypted, unsigned rendition. Repair uniquely matched navigation case, recognized media declarations, referenced image registration and mimetype packaging. Never infer missing prose, spine order or ambiguous link destinations. Unsupported problems require review.
- The local CLI and tests do not implement the public API, device certification or upload sandbox. Keep those gates separate.

## Phase 7 · Word interpretation

[Reproduce the evaluation](../examples/ai_proof.py) with python -m examples.ai_proof. Each synthetic set contains six chapter markers and six distractors with contrasting typography, separated by body prose. The English local threshold of 0.94 falls above the highest chapter score on calibration distractors (0.88735) and below the lowest true chapter score (0.94216). The evaluation uses distinct strings with similar layouts. The test measures applied structural changes after evidence checks.

| Set | Existing parser | Local with explicit heading application | Incorrect promotions |
|---|---|---|---|
| Calibration | 0 of 6 | 6 of 6 | 0 |
| Held-out examples | 0 of 6 | 6 of 6 | 0 |

The assisted EPUB passed EPUBCheck 5.4.0 with no messages. This small controlled fixture does not establish real-world accuracy. [AI tests](../tests/test_ai.py) exercise consent, sample minimization, output validation, duplicate markers, cache reuse, timeout, cost controls and unchanged content. No live provider calls were made. External model quality, real billing, user consent UI and production isolation remain unverified.

## Phase 8 · PDF

**Docling migration.** The timings and visual review below describe the previous engine. The current fixed-page tests compare decoded PNGs to Docling renders. In a separate offline run on the synthetic novel and columns PDFs, Docling 2.159.1 with Heron recognized all three chapter headings but interleaved the first two rows of the columns fixture. The optional review reported disagreement and retained the geometry-based sequence. This comparison does not qualify arbitrary reading order, tables or real manuscripts.

On 2026-12-21 the [qualification runner](../examples/qualify_pdf.py) generated five synthetic books. All passed EPUBCheck 5.4.0 with zero messages. Chromium followed all eight navigation links. Timings include validation and represent one local run per file.

| Input | Output | Seconds | Checked |
|---|---|---:|---|
| Novel | Reflow | 4.87 | Three chapter destinations, recurring margins and inline emphasis |
| Scan | Reflow | 5.43 | English text recognized from a page image |
| Mixed | Reflow | 5.16 | Native text, a scanned page and a scanned region beside native content. Twelve OCR words recovered on pages 2 and 3 |
| Columns | Reflow | 4.56 | Left column followed by right column |
| Illustrated | Fixed | 4.88 | Portrait 840 × 1120 and landscape 1120 × 840 CSS pixels |

Reflow stayed within 390 and 768 px viewports. Fixed pages filled their declared viewports. [PDF tests](../tests/test_pdf.py) originally compared decoded images against PDFium renders for illustrated and mixed PDFs. They also verify that fixed layout skips OCR and check complete and partial scan text layers for duplication. See the [setup and commands](DEVELOPMENT.md#pdf-to-epub-3). Regeneration writes PDFs, EPUBs, screenshots and reports.json under out/pdf/qualification.

### Plain and typeset PDF reconstruction

On 2026-12-26, 97 targeted tests passed locally. The selection covered the PDF suites, shared chapter controls, fixed bookmarks and selected PDF and Word jobs with EPUBCheck 5.4.0 enabled. The [new synthetic manuscripts](../tests/test_pdf_structure.py) checked separate chapter labels, opening pages, repeated passages, a numbering gap, double spacing, inset verse, printed contents, bookmarks and a simple tagged PDF. Deliberately removing emphasis or a link, changing text order or moving a picture stopped reflow.

The [browser journey](../examples/qualify_web.py) passed in Chromium at 390 and 1440 pixels. It checked the PDF chapter list, accepted Low Tide, left High Tide unchecked and verified the downloaded navigation and text. The Windows test server logged nonfatal connection resets. After fixing Preserve alignment for centered front matter, five overlapping tests passed again, including a check of the packaged dedication CSS. The full browser journey was not repeated for the alignment change.

These checks used synthetic files. Accuracy on independent manuscripts, arbitrary tag trees, complex reading orders and physical readers remains unmeasured. The Word benchmark scores do not apply to PDFs.

### Automatic PDF recovery

On 2026-12-27, 108 targeted tests passed locally with EPUBCheck 5.4.0 enabled. [Reconstruction tests](../tests/test_pdf_structure.py) introduced missing and reordered passages, changed emphasis, a missing web link and a moved picture. Each rebuilt edition matched the extracted inventory. Another test removed one native cell during grouping and verified that only its page became a picture. A worker test forced the packaged comparison to fail and verified the new fixed EPUB, source order, metadata, preview and job stages. The failed-final-check and exhausted-repair cases used simulated checker results.

The [job tests](../tests/test_jobs.py) downloaded four page pictures followed by flowing text without a review decision. The CLI produced a checked fixed EPUB from two entirely ambiguous pages. The selection also covered the PDF parser, fonts, chapter controls, fixed bookmarks and selected refusal cases. These synthetic cases establish recovery behavior within the processing limits. They do not measure OCR accuracy or fidelity on real manuscripts.

The production web build, TypeScript check and [Chromium journey](../examples/qualify_web.py) passed with 390 and 1440 pixel views. The downloaded mixed PDF conversion kept page 3 as a picture, page 5 as flowing text and the chosen chapter labels in navigation. The Windows test server logged nonfatal connection resets. The forced final comparison failure was tested in the worker, outside Chromium. No physical reader or full regression suite was used.

### Limits

- Only trusted, unlocked PDFs up to 50 MB and 1,000 pages are accepted. Rendering has additional size limits. The tested profile is English, left to right, with simple prose or clearly separated columns. These examples cannot establish accuracy for arbitrary scans or reading orders.
- [Reflow](../backend/pdf/reflow.py) keeps suspected running matter by default in the CLI. The web app removes it by default when it repeats and readable text remains. An ambiguous page becomes a picture. The share of complex pages can change the recommended layout. Reflow remains available when readable text survives within the resource limits.
- Pages without native words and image regions covering at least 12% of a page are OCR candidates. Existing words are masked on overlapping full-page scans. Small scans amid text can remain images, and OCR can omit artwork or misread words. Check every OCR region against the source, especially reported locations scoring below 80. Supply alternate local language data through MANUPUB_TESSDATA. Only English data was tested.
- [Fixed layout](../backend/pdf/fixed.py) embeds one image per page, a PNG at two pixels per PDF point unless the size limit requires compression. Native page text can support search. Interactive links and semantic reading order can be lost. Verify accessibility and reader compatibility before distribution.

## Phase 9 (retired)

The earlier IDML prototype was removed. Historical results below predate this change. Both IDML and INDD are unsupported.

## Phase 11 — Backend orchestration

On 2026-12-21 the local backend passed 14 service tests in a full run of 124 passing tests with no skips. Ruff checks on backend, tests, examples and tools passed. Formatting checks on the affected Python files and pip dependency checks passed. [Setup and reproduction](DEVELOPMENT.md#local-backend) use a disposable Redis 8.12.2 instance on loopback, Python 3.12 and EPUBCheck 5.4.0.

| Check | Observed result |
|---|---|
| Anonymous API | Exercised all 14 endpoint patterns. The DOCX journey covered a cover upload, idempotent submission, two design revisions on the same baseline, scoped tickets, preview, download and repeat deletion. |
| Routes | DOC, DOCX, IDML and native EPUB ran on the standard queue. PDF analysis and fixed output ran on the heavy queue. A native package missing its mimetype returned to review with repair off, then passed after approved repair. |
| Events | Captured live events and resumed by sequence. The separate HTTPS run observed uploaded, validating, extracting, analyzing, awaiting_configuration, formatting, generating, validating_epub, quality_checking and ready in order. |
| Cancellation and recovery | Removed queued work, cancelled a running conversion during EPUBCheck, killed the supervisor, simulated an elapsed lease and retried from the saved baseline. Duplicate deliveries could not publish. A lost queue delivery was restored after advancing its queue age. |
| Expiry and privacy | Advanced the stored deadline during active work. The owner received 410 and the attempt was purged. Tested cross-session denial, stale ticket rejection, damaged checkpoint rejection, preview filtering and orphan cleanup after removing the Redis job record. |
| Transport | The [HTTPS run](../examples/qualify_jobs.py) used a temporary certificate, Uvicorn, RQ and Redis. The 1,961-byte EPUB passed EPUBCheck without messages. Its download hash matched the report. Session deletion left no job files. Regeneration writes out/jobs-qualification/report.json. |

The local profile accepts trusted samples with explicit development admission. It does not provide a public Turnstile gate, OS-level isolation, a production reverse proxy or deployment approval. External AI remains disabled. Both local and staging conversions produce EPUB only. Native preview omits source CSS and active content. The tests exercised forced deadline and lease expiry without waiting an hour. They do not establish load capacity, hardware reader compatibility or the browser journey.

## Phase 12 — Frontend

On 2026-12-21 the [Playwright exercise](../examples/qualify_web.py) passed on Windows with Chromium 159.0.8154.6, the Next.js static build, loopback HTTPS, Redis, RQ and a synthetic two-chapter DOCX. The separate interactive localhost service also passed upload, analysis and reset in Chromium.

| Check | Observed result |
|---|---|
| Responsive journey | Captured the landing page and all six steps at 390 × 844 and 1440 × 900 without horizontal overflow. Checked INDD guidance, keyboard file selection, drag and drop, disabled fixed layout and retained edits on Back. |
| Recovery | Restored a conversion on reload. Forced the event stream offline for the adjustment and finished via polling. Navigated by keyboard on the narrow viewport, cancelled, retried and downloaded the result. |
| Reader and downloads | Opened both chapters in sandboxed epub.js, toggled width and compared extracted text. Modern and Elegant EPUB bytes matched their respective revision 1 and 2 QA report hashes without a second upload. |
| Retention | Verified deletion and cleanup after shortening a second session's deadline in disposable Redis. The open page returned to upload with an expiry notice. |
| Regression | 124 Python tests passed. The standalone HTTPS backend exercise passed EPUBCheck 5.4.0 with zero messages. Production build, TypeScript, Prettier and Ruff checks passed. |

Screenshots and report.json are local under out/web-qualification. Browser testing covers synthetic Word input in Chromium. Other browsers, physical mobile devices and complete browser journeys for the other inputs remain unverified. The isolated preview strips active content and original native EPUB CSS. Staging and abuse checks are recorded below. Public deployment remains pending.

## Phase 13 — Security and deployment

On 2026-12-21 the private Windows staging profile passed its local checks. The [exercise](../examples/qualify_staging.py) used Caddy 2.10.2, ephemeral HTTPS, Redis 8.12.2, Python 3.12.10, RQ, Chromium, Java 17 and EPUBCheck 5.4.0. Evidence is in out/staging-qualification/report.json and out/phase13-tests.log.

| Check | Observed result |
|---|---|
| Admission | Invalid fixture rejected before a job was created. Caddy replaced a forged client IP. Session and IP budgets each returned 429. Chromium completed upload, analysis and reset. |
| Converter | An AppContainer read its own synthetic source, could not write it or read the neighboring canary, and could not connect to a reachable loopback listener. The sandboxed DOCX conversion and EPUBCheck completed with zero validator messages. |
| Preview and delivery | SSE replay resumed from the last event. Preview enforced sandbox CSP and rejected a foreign session. The EPUB matched its checked report hash. |
| Retention | Explicit deletion, orphan cleanup after removal of the Redis job record and forced expiry during sandbox execution passed. The final job directory was empty. |
| Regression | 141 Python tests passed. TypeScript, web production build and Ruff passed. |

The gateway and worker ran locally on Windows. Siteverify and the browser challenge used offline fixtures. The staging journey exercised synthetic DOCX. Native EPUB is covered separately by the engine and job tests. See [security limits](SECURITY.md#private-staging-controls) for disk sampling and host assumptions. Public deployment, Linux isolation, live Cloudflare verification and production qualification remain pending.

## Phase 14 private qualification

On 2026-12-21 the [18-job exercise](TESTING.md#phase-14-production-qualification) exited successfully on Windows 11 with one standard worker, four logical processors assigned, queue limit four, 8 GiB disk reserve and offline Turnstile. Local evidence is in `out/production-qualification/20261221T133458Z` under load.json, readers.json, summary.json and per-job QA files and screenshots. The run used Python 3.12.12, Temurin 17.0.21.1, Redis 8.12.2, Caddy 2.10.2, EPUBCheck 5.4.0, EbookLib 0.21, EPUB.js 0.3.93 and Chromium 159.0.8154.112.

| Input | Jobs passed | Median seconds | p95 and p99 seconds | Jobs per active minute in dedicated batches |
|---|---:|---:|---:|---:|
| DOCX | 9/9 | 72.866 | 92.887 | 1.809 |
| EPUB | 9/9 | 42.296 | 65.282 | 3.627 |

The first attempt timed out during sandbox startup and left a locked runtime DLL at teardown. The retry checked access isolation and ran a synthetic conversion with EPUBCheck before starting the client clock. This took 432.935 seconds. The six batches took 406.846 active seconds plus a separate 61-second admission cooldown. The first measured DOCX still took 53.451 seconds in analysis. Each route has only nine samples, so both upper percentiles equal the maximum. Across batches the highest sampled process-tree RSS was 527,265,792 bytes, scratch usage was 1,322,341 bytes and three jobs waited. No sustained capacity threshold was set.

All downloaded EPUBs matched their QA hashes with zero final validator messages. Seven valid EPUBs were unchanged. Repairs corrected an EPUB 2 navigation path and restored the EPUB 3 mimetype entry. Ordered text, emphasis, chapter navigation and layout passed at 390 and 768 pixels. Review of all 12 distinct opening screenshots among 36 captures showed no horizontal clipping. Each batch purged its jobs and the successful stack removed its temporary directory. The proxy log filter and nested process shutdown changes were tested separately after the retry started. All 31 backend job cases passed across the main run and a DOC rerun after installing POI. Nine report and stack tests passed.

Keep public admission closed. The sample covers synthetic prose and short bursts. Hardware checks, sustained testing on the deployment host, live admission controls and provider rates are outstanding. Cost fields remain null.

### Cold startup comparison

The 2026-12-21 rerun in `out/production-qualification/20261221T140033Z` used the same versions, four logical processors, single worker, fixture matrix and queue limit. Compare `comparison.csv` in that directory against `20261221T133458Z`. Both runs passed all 18 jobs, including two repairs, with zero final EPUBCheck messages. The reader reports matched and all 36 PNGs were byte-identical.

| Metric | Original | Rerun |
|---|---:|---:|
| Cold sandbox preflight | 432.935 s | 227.242 s |
| Active batches | 406.846 s | 251.058 s |
| Upload cooldown | 61 s | 61 s |
| DOCX median / p95 | 72.866 / 92.887 s | 41.093 / 66.548 s |
| EPUB median / p95 | 42.296 / 65.282 s | 30.421 / 56.888 s |
| Jobs per active minute | 2.655 | 4.302 |
| Peak sampled batch RSS | 527,265,792 bytes | 634,548,224 bytes |

A separate sequential probe reproduced the delay at 430.141 seconds. Copying the runtime took 2 seconds outside this measurement. Overlapping first imports in five short-lived sandbox children reduced the fresh preflight by 47.5%. The rerun spent 121.053 seconds loading dependencies and testing isolation, 49.434 seconds on remaining imports and book generation, 7.547 seconds validating and 49.208 seconds in other launch and teardown work. A separate previously loaded runtime took 11.64 seconds. No persistent cache, permission changes or timeout increases were needed for the optimization.

All six batches finished faster. Five individual jobs took longer, including the EPUB 3 repair and large EPUB. Scheduling order differed between concurrent submissions. Peak sampled batch memory increased 20.35%. This measurement excludes preflight helpers. Some independent browser tests overlapped startup. One run per configuration cannot isolate the cause of every timing difference or establish sustained capacity.

The web exercise passed at 390 and 1440 pixels with two verified revisions, a simulated capabilities outage, retry, dismissible input errors, keyboard navigation and expiry cleanup. A separate 320-pixel check covered EPUB selection, guidance, overflow and focus on removal. The initial 404 was the automatic favicon request. After the load test, local and staging servers were updated to return 204 for that request. The web rerun and gateway regression passed. The intentional outage and interrupted event stream generated network errors and Windows connection resets. No uncaught page exceptions were reported.

## Phase 17 · Word pagination and structure

Local verification used [synthetic DOCX and binary DOC samples](../tests/test_word_layout.py). Apache POI read the stored DOC fixture with headless Java. Tests read file records directly without invoking an office application or querying a printer.

- Classic produced five spine entries for the title page, copyright page, dedication, opening chapter and epilogue. A break within the chapter kept its prose in that chapter. Both inputs retained Roman and decimal numbering evidence and a restart at one.
- Preserve formatting kept the original single spine entry with five CSS break markers. Both modes passed EPUBCheck on both formats. A separate Modern and Elegant run checked the five navigation labels, spine length, EPUBCheck and unchanged source hashes for each format.
- The static web build and TypeScript check passed. The [Chromium journey](../examples/qualify_web.py) at 390 and 1440 pixels included analysis of an unlabeled DOCX, five regions, the dedication in region three, four manual breaks in the report and an EPUB hash check. The deliberate outage and dropped event stream produced network errors during recovery testing.

These heuristics use saved layout evidence and English text patterns. Automatic page wraps depend on rendering, and missing pagination cannot be recovered exactly. Binary DOC browser upload, physical readers and a representative collection of author manuscripts remain outside this check.

The complete local regression run passed all 146 tests with EPUBCheck, POI, Redis and Caddy available. Ruff and git diff --check passed. Phase 18 remains pending.

## Phase 18 · Word element coverage

The local full suite passed all 151 tests collected at launch. After adding two more cases for typed patterns and ordinary prose and extending rendered checks, the focused engine and Word run passed all 36 tests. These runs overlap. Ruff, git diff --check, the web build and TypeScript passed.

The [synthetic inventory](../tests/test_word_elements.py) exercised all 42 categories in DOCX, counting lists and tables together. Each preset passed EPUBCheck and showed the expected CSS classes. Headless Chromium checked chapter and subtitle sizing, captions, opening and body indents and overflow at 390 pixels. The browser journey passed at 390 and 1440 pixels with opening-paragraph counts. The separate reader exercise verified navigation with EbookLib and Chromium and regenerated the three preset samples. The web and engine preview hashes match their respective samples.

The DOC tests cover binary prose and pagination. DOC notes still require a DOCX export. Typed notes and tab-separated rows receive styling without synthetic links or structural conversion. Saved TOC fields are read from cached text only. Unknown or unfinished fields require review. English inference can misclassify ambiguous lines. No physical reader or representative author corpus was used.

## Phases 19 and 20 · Confidence and Word role corrections

Local verification used the [confidence and correction tests](../tests/test_word_review.py) and the [web journey](../examples/qualify_web.py). The production web build, TypeScript, Ruff and whitespace checks passed. At that time Chromium also exercised a role review panel. That panel has since been removed from the web app, so its result no longer describes the product. Role corrections remain covered through the API tests. The simulated service outage and event interruption produced expected network errors.

A separate export exercise applied a dedication-to-body correction to synthetic DOC and DOCX files with Classic, Modern and Elegant. All six EPUBs passed EPUBCheck. Each retained the original line once, omitted the dedication navigation entry and used the confirmed title and author. The baseline model remained unchanged. Confidence describes the evidence available to the local rules. Accuracy on author manuscripts and physical readers has not been measured.

The full local regression suite passed all 156 tests with EPUBCheck, POI, Redis, Caddy and Chromium enabled.

## Word detection follow-up

The [2026-12-26 benchmark](WORD-BENCHMARK.md) records the local synthetic results and gaps separately from historical qualification. A Chromium check at 390 and 1440 pixels verified that an accepted, renamed suggestion reached EPUB navigation while an unchecked suggestion stayed out.

## Phase 21 · Conversion review fixes

Checked locally on 2026-12-23 with synthetic files. The full suite passed 215 tests with 1 skipped (see [testing](TESTING.md#conversion-review-fixes)). All 33 DOCX feature samples and 6 DOC samples that had failed or lost formatting in the review, plus 7 of 10 PDF samples, built in two designs each. All 92 EPUBs passed EPUBCheck 5.4.0 without errors or warnings. The other 3 PDFs, one with a borderless table and two with text over artwork, are refused for reflow with a plain explanation and offered as fixed layout. A 20-page photo PDF that had exceeded the size limit became a 26 MB fixed-layout EPUB at 144 dpi with compressed pictures.

The [web journey](../examples/qualify_web.py) passed in Chromium at 390 and 1440 pixels, including a locked PDF, the language choice, header removal, a chapter correction and a title-based file name.

Limits:

- DOC footnotes and endnotes are refused with a request for a DOCX copy. No sample was available for DOC text boxes, so that path is untested.
- Borderless tables are not rebuilt. The page is kept as a picture, or the PDF is offered as fixed layout.
- Text recognition was tested in English only. Other languages need their Tesseract data installed.
- No physical reader, author manuscript or non-Chromium browser was used. The two private print books from the [output audit](OUTPUT-AUDIT.md) were not available, so they were not converted again after these changes.

## Phases 22 and 23 · Word output audit

On 2026-12-29, the same two authorized raw DOCX files were converted before and after the fixes. Private sources, derived copies and screenshots remain outside Git. The first book's typeset PDF and edited EPUB established editorial order only. Two headings added during editing were absent from the DOCX and excluded from the denominator. The second book has 23 numbered chapters and four other named destinations.

| Case | Phase 22 linked starts | Phase 23 linked starts |
|---|---:|---:|
| Mixed headings, Side A | 5/20 | 20/20 |
| Mixed headings, Keep | 5/20 | 20/20 |
| Normal paragraphs, Orchard | 27/27 | 27/27 |
| Normal paragraphs, Keep | 25/27 | 27/27 |

Applying Heading 1 to diagnostic copies in Phase 22 restored named destinations but left a nested number at the top level and an oversized title clipped. Phase 23 used only the unchanged sources. The nested number now links to an H2 within its parent file. Seven empty automatic notes produced no orphan markers or return arrows. All four exports passed EPUBCheck 5.4.0 without repairs. Independent spine comparisons matched 184 and 2,215 nonempty source paragraphs per mode in order after whitespace normalization, excluding generated markers. The original seven file hashes matched.

EPUB.js in Chromium loaded all 96 spine documents at 390 and 768 px and at 390 px with a 32 px root font. No measured text block overflowed. One representative forward and backward page turn per book and mode passed at both standard widths. The second book's largest gap in Keep fell from 668 to 187 px at default size. The synthetic benchmark found all 549 chapter starts without extras on 100 files. See [Word reflow regression cases](../tests/test_word_reflow.py). These examples informed the fixes. Physical readers, native apps, independent field accuracy and the web upload journey remain unverified in this phase.

## Phase 24 · Unseen Word manuscripts

On 2026-12-29, two further authorized DOCX files were converted locally with the unchanged Phase 23 engine, once in Keep and once with a genre template. The edited EPUB 2 editions supplied evidence for reading order, chapter boundaries and typography. Each had a single NCX entry and existing validation errors. Neither supplied book content, covers or fonts to the exports. The runs used explicit title, author and English language metadata. Both source titles were absent from the Word file properties and one creator differed from the published byline.

| Case, per mode | Source paragraphs in order | Numbered chapters linked | Correct chapter starts | Extra chapter starts | Scene markers retained |
|---|---:|---:|---:|---:|---:|
| Memoir, Keep and Daybook | 522/522 | 9/9 | 9/9 | 1 | 14/14 |
| Fantasy, Keep and Atlas | 8,556/8,556 | 10/10 | 5/10 | 13 | 132/132 |

The memoir retained both ordered lists (5 and 28 items). Its separately linked closing verse counted as an extra chapter under the numbered-chapter rule. Daybook did not classify the 43 lines of the two long poems as verse. In the fantasy book, Word outline level 2 applied to Chapters 1–5 and continued into 11 paragraphs of Chapter 3. Both exports grouped these chapters under front matter and styled those paragraphs as headings. Chapters 6–10 had no explicit outline level and became top-level chapters. The appendix was linked but split into additional chapters, including a standalone scene marker with Word outline level 1.

The [Word benchmark](WORD-BENCHMARK.md) compared 9,047 visible blocks with provisional labels recorded before conversion. Two native lists accounted for 33 source paragraphs. Block accuracy was 98.38% and macro F1 was 42.69% across 15 roles. The provisional labels count typed lists as ordinary paragraphs, distinguish section titles from chapters and use a quotation heuristic for dialogue. This is a diagnostic score without independent human adjudication. It cannot establish field accuracy. These two cases are now regression material.

All four EPUB 3 files passed EPUBCheck 5.4.0 without repairs. An independent DOCX and spine comparison matched every nonempty paragraph in order after whitespace normalization, including special hyphens. Inline bold and italic marks matched on exported paragraphs, excluding headings. EPUB.js in Chromium followed 136/136 links at 390 px. All 60 spine documents loaded at 390 and 768 px and at 390 px with a 32 px root font. No measured text block overflowed. One forward and return turn passed per export at both standard widths. All four original file hashes matched. Private files and screenshots stayed outside Git. The web upload flow, native apps, physical readers and the full regression suite were outside this audit. Engine and UI behavior were unchanged.

## Phase 25 · Word heading priority

On 2026-12-29, the original fantasy DOCX from Phase 24 was compared with a separate downloaded app export. The first file of that export held 4,632 nonempty paragraphs, including title material and Chapters 1–5. Only Chapters 6–10 started at the top level. Eleven ordinary paragraphs appeared as headings, and a scene marker had its own file.

Local worker analysis, the two draft previews and fresh Expedition and Keep exports now agree on a three-line title page, ten numbered chapter files and one appendix. The two title lines supply the complete metadata title. The 24 subordinate links stay within the appendix. Chapter 1 is the body landmark. Both exports matched all 8,556 nonempty DOCX paragraphs by section after whitespace normalization, retained all 132 scene markers, and passed EPUBCheck 5.4.0 without repairs. Both input hashes matched afterward.

EPUB.js in Chromium followed 72/72 links and loaded all 24 files at 390 and 768 px and at 390 px with 32 px root text. No measured text overflowed. A forward and return turn passed from Chapter 1 in each mode at both standard widths. The Word and chapter test suites passed 91 tests. This focused regression used the worker and browser reader. It did not exercise a hosted upload, physical device, unrelated manuscripts or the full synthetic benchmark.

## Paged reader

Checked locally on 2026-12-23 with synthetic books in Chromium, using foliate-js 1.0.1 inside the opaque sandbox. The [web journey](../examples/qualify_web.py) passed at 390 and 1440 pixels, including page turns by button, tap and arrow key, movement between chapters and a check that no text is cut off at a page edge. A separate run with simulated touch input covered sideways swipes, taps, vertical swipes that scroll the web page, keeping the place after a resize, manual Word breaks, a tall picture and fixed PDF pages. The frame stayed unable to read its parent page. The TypeScript check, web build and job tests passed (39 passed, 1 skipped). Other Python suites were not rerun because no backend code changed. Real tablets, Kindle hardware and other browsers were not tested.

## Cleaner generated files

Checked locally on 2026-12-23 with synthetic books, after the file names, IDs, classes, text runs and stylesheet were [cleaned up](FORMATTING-ENGINE.md#generated-files). The full suite passed 243 tests with 1 skipped, and the [web journey](../examples/qualify_web.py) passed in Chromium. Six books in four designs were built with the old and new code. All 24 new EPUBs passed EPUBCheck 5.4.0 without errors or warnings. In Chromium at 390 and 768 pixels every visible character kept its style, and body text kept its position within half a pixel across. The exception is Modern headings that were already bold in Word, which no longer use Arial Black, so one long heading takes a line less. No physical reader was used.

## Restyled EPUB input

Checked locally on 2026-12-23. The full suite passed 263 tests with 1 skipped. Of 144 distinct local EPUBs, mostly Manupub output from synthetic and private books, 137 were read, rebuilt in all three templates and read back with identical text. The other 7 hold only pictures and were refused. A synthetic EPUB 2 in the style of other tools passed EPUBCheck 5.4.0 without messages in all three templates. The [web journey](../examples/qualify_web.py) passed in Chromium, including repair, a template change, an edited title and an unticked chapter on a re-uploaded book.

Limits: commercially produced EPUBs and physical readers were not tested. CSS selectors with attributes, siblings or pseudo classes are ignored when looking for emphasis, so such italics can be lost.

## Advanced fixed pages

2026-12-29. Automatic selection passed 81 targeted local tests together with EPUBCheck 5.4.0 and Chrome. The run covered [layer detection and rendering](../tests/test_advanced_fixed.py), the PDF and layout suites, two worker/API jobs and three recovery tests. The rebuilt app preselected fixed layout for the illustrated sample. The browser proceeded without format, engine, spread or panel clicks at 390 and 1440 pixels and downloaded an EPUB containing live type and comic links. The API test confirmed the download hash. The web build, TypeScript and targeted Ruff checks passed.

Tests distinguish image-only scans with hidden OCR from comics with detectable gutters. A recipe with two large pictures retained its live text without panel links. A forced separation failure kept page two as an image and preserved live text on pages one and three. Tests also exercised automatic image output after inspection failure, complete separation failure or an artificially reduced layer budget. The previous manual settings are no longer exposed.

The four-page sample produced three pages with live text, one embedded subset, four comic links and an image-only page. A rotated note stayed in the artwork. The sample passed EPUBCheck without messages. Chrome loaded the embedded font and displayed each exported XHTML page at 840 by 1120. Mean absolute channel differences from PDFium stayed below one level out of 255 per page. Tapping a panel enlarged it and tapping again restored the page. Other cases covered a simulated font permission refusal, a forced separation failure, outline-only panels and full-bleed art without gutters.

The in-app preview uses PDF page images. Renderer checks opened the exported XHTML separately. No physical reader, retail platform or real publisher manuscript was tested. Reader support for SVG selection, facing pages and CSS fragment zoom remains unverified outside Chrome. The tests verify spread metadata, not a device’s two-page view.

## Layout detection and guided flow

Checked locally on 2026-12-25 with synthetic books, after adding [flowing text or fixed pages](CONVERSION-PIPELINES.md#flowing-text-or-fixed-pages), the formatting check, the second contents list and the shorter web flow. The full suite passed 344 tests. The 33 that need Chromium were skipped there and passed in a separate run. The [web journey](../examples/qualify_web.py) passed at 390 and 1440 pixels, including a picture book, field errors, in-page confirmation and changed settings after cancelling. The [private staging exercise](../examples/qualify_staging.py) passed.

All 17 sample files got the expected result: picture books, a comic and an illustrated cookbook in PDF kept their pages, while a novel, a novel with maps and a scanned novel flowed.

Limits: the samples were made for this check, so accuracy on author manuscripts is unknown. The picture and word thresholds are provisional. Word files cannot produce fixed pages. No physical reader, retailer preview tool or non-Chromium browser was used.

## Live details, covers and added pages

Checked locally on 2026-12-25 with synthetic books, after adding the [live preview, covers and book pages](UI-UX-SPEC.md#cover-and-book-pages). The [web journey](../examples/qualify_web.py) passed at 390 and 1440 pixels. It covers the preview following the title, publisher, copyright page and cover, a small-cover warning, a PDF that gains a title page, and reopening Format on a converted book. The full suite passed 390 tests with none skipped, and the [private staging exercise](../examples/qualify_staging.py) passed.

Limits: a title page is recognized from Word styles and common wording, so an unusual one may be missed and a second one offered. The live preview does not show chapter changes. No physical reader, retailer or non-Chromium browser was used.

## Geist and the fixed action bar

Checked locally on 2026-12-25 with synthetic books in Chromium, after replacing Graphik with Geist and keeping the buttons of each step in view. A novel in PDF, two Word files and a comic were walked through all five steps at 390, 768, 1024 and 1440 pixels without console errors or sideways overflow. The next action stayed on screen at the top, middle and end of Format and Configure. The [web journey](../examples/qualify_web.py) and the [private staging exercise](../examples/qualify_staging.py) passed. The Python suite was not rerun, because no backend code changed. No real phone or other browser was used.

## Process panel and landing page

Checked locally on 2026-12-25 in Chromium, after the redesign of the landing page, the process screens and the type scale. A synthetic DOCX was walked from upload to download and deletion at 390, 835 and 1440 pixels, with a reload during conversion. A synthetic PDF was cancelled during conversion at 390 and 1440 pixels. There were no console errors or sideways overflow, and buttons on the landing page were at least 44 pixels high with touch. The build and type check passed. The failed state shares its layout with the cancelled one and was not triggered. The [web journey](../examples/qualify_web.py) was updated for the new panel but not rerun, and neither was the Python suite. No real phone or other browser was used.

## Two-column steps and preview controls

Checked locally on 2026-12-25 in Chromium, after moving Format, Configure and Download into the [two-column panel](UI-UX-SPEC.md#two-column-panel). A synthetic DOCX at 390, 768 and 1080 pixels and a synthetic PDF at 1440 pixels were walked from upload to download and deletion. The runs covered zoom, page turns, all format choices the file allowed, a wrong ISBN and font choices, with full screen and Fit Width at the two larger widths. Zooming kept the page count, and the step buttons kept their place on the page while scrolling. There were no console errors or sideways overflow. The build and type check passed. The [web journey](../examples/qualify_web.py) and the Python suite were not run. EPUB input, picture books, real phones and other browsers were not checked.

## Geist styling

Checked locally on 2026-12-25 in Chromium, after replacing the red brand with the [design system](DESIGN-SYSTEM.md). One synthetic DOCX was walked from upload to download and deletion at 390 and 1440 pixels without console errors or sideways overflow. The wrong ISBN, field focus, drag and dialog states were viewed, and buttons and lists outside labels were at least 44 pixels high at 390 pixels with touch. Color contrast was calculated from the theme values. The build and type check passed. The [web journey](../examples/qualify_web.py) was updated for the new action color but not rerun, and neither was the Python suite, because only styling changed. No real phone, other browser or forced-colors mode was used.

## Formatting audit

Checked locally on 2026-12-31 with synthetic files only. Eleven Word manuscripts and six PDFs were made to stress formatting, and their output was compared before and after. Fixed for Word: poems typed line by line, titles in poetry books, dropped initials, default, contextual and automatic spacing, lengths on large text, light headings, fallback font families, picture size, side and crop, and tables without borders. Fixed for PDF: poems on the prose margin or centred on the page, and dropped initials that became pictures.

- The 22 EPUB files from the Word manuscripts passed EPUBCheck. They were built before the last rule, which rejects lines ending in a divided word.
- Five further PDFs without poems (ragged, narrow, block, two-column and short lists) read the same as before. The two-column file still becomes page pictures.
- The Word benchmark did not change: 549 of 549 chapters, no extra starts and macro F1 of 99.74%.
- In 28 test files, 660 tests passed, one browser journey was skipped and one failed. The failure, `test_template_samples_are_current`, predated the audit: the 78 saved samples lacked one `overflow-wrap` rule. They were regenerated afterwards and the test passed on its own. The other files were not rerun.

Haiku and very short unpunctuated poems remain ordinary paragraphs unless they are inset, centred or italic. Highlighting is not kept. No real manuscript, physical reader or web journey was checked, so this is regression evidence only.
