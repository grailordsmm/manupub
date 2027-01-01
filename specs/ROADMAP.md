# Engineering sequence and decision register

## 2026-12-21 · Local engine milestone

Phases 0–6 implemented for the tested local profiles in [qualification](QUALIFICATION.md). The three template samples were approved by the user. Phase 7 passed the [local Word analysis milestone](AI-ENGINE.md). The network adapter has contract tests only. Phase 8 passed [local reflow and fixed-layout qualification](QUALIFICATION.md#phase-8--pdf) on 2026-12-21. Phase 11 passed [local backend qualification](QUALIFICATION.md#phase-11--backend-orchestration) on 2026-12-21. Phase 12 passed [local frontend qualification](QUALIFICATION.md#phase-12--frontend) on 2026-12-21. Phase 13 passed [private Windows staging](QUALIFICATION.md#phase-13--security-and-deployment) on 2026-12-21 with synthetic DOCX and offline Turnstile fixtures. Phase 14 passed the [private 18-job DOCX and EPUB run](QUALIFICATION.md#phase-14-private-qualification) on 2026-12-21. Sustained host capacity, hardware readers and operating costs remain open. Hardware readers, public hosting, additional formats and production testing remain outside this milestone.

| Phase | Work | Evidence required to advance |
|---|---|---|
| 0 | Feasibility and fixture library | Identify permitted tools, benchmark representative files and record unresolved licensing or runtime constraints |
| 1 | Book JSON | Typed schema, reference checks and lossless round trips |
| 2 | DOC and DOCX | Raw and styled fixtures match independently prepared inventories |
| 3 | Template formatting | Seventy-eight genre designs render distinct samples without content drift |
| 4 | Style preservation | Styled Word, poetry and notes retain intended semantics |
| 5 | EPUB generation | Selected builder emits readable EPUB 3 and working TOC |
| 6 | Validation and repair | Native and generated examples pass all applicable gates. Unsafe changes stop for review |
| 7 | Conditional AI | Demonstrate improvement over deterministic baseline on ambiguous cases. Verify opt-out and budget behavior |
| 8 | PDF | Qualify reflow and fixed layout separately, including mixed scans |
| 9 | Deferred | InDesign conversion is outside the current Word and PDF scope. |
| 10 | Retired | EPUB is the only book output. |
| 11 | Backend orchestration | Verify API, queue, cancellation, recovery, SSE and expiry across revisions |
| 12 | Frontend | Complete the five-step anonymous journey and adjustment flow |
| 13 | Security and deployment | Pass abuse, isolation, preview and cleanup tests on staging |
| 14 | Production qualification | Review quality, reader compatibility, load, capacity and operating cost for each enabled route |
| 15 | [Conversion output audit](OUTPUT-AUDIT.md) | Capture baseline failures and compare representative outputs with independent reference material before editing |
| 16 | [Conversion fidelity corrections](OUTPUT-AUDIT.md) | Recheck source inventory, navigation, visual samples and residual differences after fixes |
| 17 | [Word pagination and automatic structure](FORMATTING-ENGINE.md#automatic-word-structure) | Check DOC and DOCX page boundaries, front matter, chapter navigation, direct conversion, preset exports and browser analysis |
| 18 | [Word element detection and styling](FORMATTING-ENGINE.md#word-elements) | Verify all 43 categories across template exports, contents handling, ambiguous prose and source integrity |
| 19 | Word confidence and evidence | Check explicit, contextual and ambiguous lines on the immutable source |
| 20 | Internal Word role corrections | Validate role changes, navigation, revision isolation and template-only behavior through the API. The earlier review panel was removed from the web app |
| 21 | Conversion review fixes | Convert rich Word and PDF features with warnings, explain refusals, correct chapters, offer header removal and pass the [recorded checks](QUALIFICATION.md#phase-21--conversion-review-fixes) |
| 22 | Real manuscript baseline | Compare unchanged Word sources, supplied outputs and fresh exports. Isolate the effect of Heading 1 on copies. |
| 23 | Word navigation and reflow | Repeat the [two private cases](QUALIFICATION.md#phases-22-and-23--word-output-audit) in both modes and check narrow screens, enlarged text, links and content order. |
| 24 | [Unseen Word manuscripts](QUALIFICATION.md#phase-24--unseen-word-manuscripts) | Check two new DOCX files against edited EPUBs. Score chapter hierarchy separately from link validity, body text and reader layout. |
| 25 | [Word heading priority](QUALIFICATION.md#phase-25--word-heading-priority) | Check the isolated title page, numbered chapters, prose, scene markers and appendix depth against the downloaded fantasy export in both modes. |

## Manuscript detection follow-up

The [local Word benchmark](WORD-BENCHMARK.md) reached 99.74% macro F1 on the 100 synthetic evaluation layouts in the Phase 23 rerun. Phase 24 preserved all source paragraphs but found only 14 of 19 numbered chapters at the correct level. Phase 25 recovered the five missed chapters on the fantasy regression case. Memoir verse formatting and the 95% macro F1 target with zero unexplained text loss on an independent, human-labeled corpus remain open.

## Open decisions

| Decision | Evidence needed | Until resolved |
|---|---|---|
| PDF hosting | Review the [local PDF stack](TECH-STACK.md), bundled notices and corpus fidelity for the deployment target | Keep PDF conversion local |
| External AI | Before public use, verify OpenAI model, terms, token rates, real usage and independent calibration | Local analysis only |
| Public capacity | Benchmark safe archive, runtime, rate and queue limits, OCR quality, visual tolerances and cost | Keep public admission closed until limits are tested |

When resolving a row record the date, decision, tested versions, evidence location, remaining limitations and affected specs. Revisit when tools or hosting conditions change.


## Open items

Work and known problems without a decision to make. Remove an item once it is resolved.

Before a public launch:

- Replace or remove the made-up author reviews.
- Check each store's rules for the use of its logo.
- Confirm that contact@, privacy@ and security@manupub.com receive mail.
- Set up Resend for the contact form as the [launch gate](DEPLOYMENT.md#public-launch-gate) describes, then send a real message. Only a simulated Resend has been tested.
- Set up the deletion of emailed books 30 days after the work is finished, which the privacy policy promises. Nothing automates it.
- Mention on the privacy page that the theme choice stays in the browser's local storage.
- Measure long and scanned PDFs on the server. Production allows 280 processor seconds and 300 seconds in total per conversion.
- Check the [production install](DEPLOYMENT.md#linux-production-profile) on the real server: systemd limits, AppArmor, CloudPanel, Turnstile and a reboot.

Conversion:

- Try 10 to 20 authorized real manuscripts, kept outside the checkout, and check the results on physical readers.
- Short poems without punctuation can stay ordinary paragraphs, a synthetic two-column PDF becomes page pictures, and highlighting is not kept.

Interface:

- The preview of a finished EPUB was only checked in Chromium. Install the Firefox and WebKit builds of Playwright and run `tests/test_epub_reader.py`, which then covers all three.
- The header logo kept moving under Chrome's emulated reduced motion. Check it with animation effects turned off in the operating system.

## Local conversion follow-up

2026-12-29. The [automatic fixed-layout exporter](CONVERSION-PIPELINES.md#advanced-fixed-pages) uses [pypdfium2](https://github.com/pypdfium2-team/pypdfium2) 5.15.2 for PDF inspection and layered output in the worker. Use the platform wheel with bundled native PDFium in a single isolated worker process. The installed package lists BSD-3-Clause, Apache-2.0 and bundled third-party licenses. Keep its notices with redistributed builds. Public hosting review and physical-reader tests remain open. [Local fixtures](QUALIFICATION.md#advanced-fixed-pages) cover automatic selection, layers and image fallback. The image route still uses Docling.

The updated rules exceed the synthetic Word role target on the existing generator. Real-world evaluation, broader legacy and multilingual fixtures, OCR error rates, and device checks remain open. See the Word benchmark follow-up and the conversion pipeline limits.
