# Development Guide

Setup, commands and checks for working on Manupub. See the [README](../README.md) for what the app does. It currently runs locally with trusted files and is not ready for public hosting.

[Project guide](../AGENTS.md) · [Roadmap](ROADMAP.md) · [Qualification and limits](QUALIFICATION.md)

## Repository

| Folder | Contents |
|---|---|
| `backend/` | Conversion engine, CLI, API, workers, genre designs and bundled fonts |
| `apps/web/` | Next.js website, converter interface, pages and blog posts |
| `examples/` | Sample generators, the local web launcher and qualification runs |
| `tools/` | Installers for POI and OCR data, and the font and staging runtime tools |
| `tests/` | Python tests and fixtures |
| `specs/` | Design contracts and recorded results |
| `deploy/` | Caddy gateway configuration |

## Set Up on Windows

Use Python 3.12, JDK 17 and an unpacked EPUBCheck 5.4.0 distribution. Adjust the jar path below. The POI installer fetches pinned Java dependencies from Maven Central and checks them against [the lock file](../tools/poi.json). It is only needed for binary DOC input.

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python tools/install_poi.py
$env:EPUBCHECK_JAR = 'C:\tools\epubcheck-5.4.0\epubcheck.jar'
```

## Convert and Repair

Run the sample generator once. Use a new output filename for each run. The output directory must already exist and support hard links.

```powershell
python examples/manuscript.py
python -m backend out/sample.docx out/book.epub --language en --design fiction-hearth
python -m backend tests/fixtures/styled.doc out/legacy.epub --language en --design preserve --title Harbour --author Lee
python -m backend out/book.epub out/checked.epub
```

Word accepts preserve or any [genre design](FORMATTING-ENGINE.md#genre-designs-version-3), such as fiction-hearth or fantasy-atlas. Supply --title and --author when missing. Optional --publisher, --isbn and --cover add metadata or a local PNG, JPEG or GIF cover. With a genre design, choose [bundled fonts](../backend/fonts/catalog.json) by ID through --title-font, --subtitle-font, --author-font, --headings-font and --body-font. The recommendation is advisory. Use --no-repair to disable safe fixes. Existing EPUBs keep their version and design unless you pass --design with a genre design, which builds a restyled EPUB 3. Never overwrite the source.

The command prints a JSON report on standard output. Check inferred headings, substitutions and validation messages. An unresolved validation error returns a nonzero status and no output EPUB. Use only trusted local files until the public worker sandbox is implemented. No office software or printer integration is used.

## PDF to EPUB 3

Docling Parse handles text extraction and page rendering. Install the updated requirements before running the CLI or worker. The default route needs no model download. For optional offline column review, run the following once in the active Python environment and set the two environment variables in the worker process. The model is pinned to the tested revision.

```powershell
python -m pip install docling==2.159.1
hf download docling-project/docling-layout-heron config.json preprocessor_config.json model.safetensors --revision 8f39ad3c0b4c58e9c2d2c84a38465abf757272d8 --local-dir .tools/heron/docling-project--docling-layout-heron
$env:MANUPUB_DOCLING_ARTIFACTS = (Resolve-Path .tools/heron).Path
$env:HF_HUB_OFFLINE = "1"
```

Inspect `analysis.layoutReview` for column pages. A disagreement can reflect omitted margins or a different reading order. Review warnings against the source. Model output never replaces extracted text.

Choose a layout explicitly. Reflowable output lets readers resize text. Any number of complex pages can stay as pictures alongside flowing text within the image budget. Fixed layout keeps every page as a picture and includes native page text for search where available. It loses interactive links and adjustable text size. Both require a language. Supply `--title` and `--author` if the PDF lacks usable metadata.

Install the English OCR data for scanned or mixed reflow. The installer verifies the download and conversion runs locally. These examples use the QA sample generator.

```powershell
python -m pip install -r requirements-qa.txt
python tools/install_ocr.py
python -m examples.pdf_samples
python -m backend out/pdf/novel.pdf out/novel.epub --layout reflowable --language en --design fiction-hearth --remove-running-matter
python -m backend out/pdf/mixed.pdf out/mixed.epub --layout reflowable --language en --design preserve
python -m backend out/pdf/illustrated.pdf out/illustrated.epub --layout fixed --language en
```

Review the reported reading order and OCR against the original. In the CLI, repeated headers and footers stay unless you request removal. The web app offers to leave them out when they clearly repeat. See [PDF limits and results](QUALIFICATION.md#phase-8--pdf).

For both plain and typeset manuscripts, Manupub reconstructs flowing text directly from the PDF. It checks visible headings against usable tags, bookmarks and printed contents. Chapter suggestions are optional. Renaming changes the contents label and leaves the printed heading intact. The converter keeps distinct repeated passages, uncertain hyphens and unclear paragraph boundaries. See [PDF reconstruction](CONVERSION-PIPELINES.md#pdf-page-text).

If reconstructed text, emphasis, web links or pictures fail comparison, Manupub rebuilds from the original extracted lines and checks again. With automatic repair enabled, an unverifiable reflow can still produce a checked fixed-layout EPUB from the original PDF. Look for `layout` and `recovery` in the report. This fallback retains book metadata but cannot include a replacement cover, chapter edits, added pages or a new design. Use `--no-repair` to prevent an automatic change of layout in the CLI.

## Local Web App

Complete the [backend setup](#local-backend), including MANUPUB_TEST_REDIS and EPUBCHECK_JAR. From the repository root with the Python environment active and Node 24 installed, run

```powershell
npm.cmd --prefix apps/web ci
npm.cmd --prefix apps/web run build
npm.cmd --prefix apps/web run check
python -m examples.local_web
```

Open [Manupub](http://localhost:8012) in Chromium. Use the exact localhost address so the browser accepts the session cookies. The launcher starts its own Redis instance, API, standard and heavy workers and cleanup process. Stop the stack with Ctrl+C or run `New-Item -ItemType File -Force out/stop-local-web` from the repository root. Uploads are temporary and follow the [deletion times](SECURITY.md#retention-and-observability). An idle draft is deleted after 10 minutes. The finished EPUB is removed from the server once the browser receives it and then exists only in that tab, so download it before closing. Rebuild after frontend edits.

Use trusted files only. Keep this development server on loopback. The 50 MB upload limit applies to DOC, DOCX, PDF and EPUB. Each conversion produces a checked EPUB. Its QA report is available through the API.

For [browser qualification](QUALIFICATION.md#phase-12--frontend), install Playwright Chromium or set CHROMIUM_PATH and run `python -m examples.qualify_web` after building. It uses a separate disposable HTTPS service and writes synthetic screenshots and report.json under out/web-qualification.

## Pages and Blog Posts

Pages and posts are Markdown files that the web build turns into static pages.

| File | Address |
|---|---|
| `apps/web/content/posts/my-post.md` | `/posts/my-post/`, listed on `/posts/` |
| `apps/web/content/pages/my-page.md` | `/my-page/` |
| `apps/web/public/media/photo.jpg` | `/media/photo.jpg` |

The table shows example addresses. The [About page](../apps/web/app/about/page.tsx) at `/about/`, the [contact page](../apps/web/app/contact/page.tsx) at `/contact/`, the [security page](../apps/web/app/security/page.tsx) at `/security/` and the [privacy policy](../apps/web/app/privacy/page.tsx) at `/privacy/` are React pages, as are the [terms](../apps/web/app/terms/page.tsx) at `/terms/`. Their claims must pass the [public launch gate](DEPLOYMENT.md#public-launch-gate).

Name each file in lowercase with hyphens. Begin with these details

```markdown
---
title: My Post
description: One sentence for the blog list and search engines.
date: 2026-12-28
updated: 2027-01-15
category: Guides
image: /media/photo.jpg
imageAlt: What the picture shows
draft: true
---

The text starts here.
```

Title and description are required, and posts need a date. The rest is optional. Pages ignore the category. A page can add `searchTitle` for a fuller title in search results than its heading. The title is the main heading, so start sections with `##`. Raw HTML tags are left out. Set `draft` to `false` and rebuild to publish. The date is shown but does not schedule anything. Add `updated` only after a real change to the text, not for a typo. It is shown beside the date and given to search engines. To preview drafts, run `npx.cmd next dev --webpack` in `apps/web`. The build stops and names the file when a detail is missing or wrong. Link to a page from the footer or another page yourself, since only posts are listed.

For a long reference page, add `guide: true`. Each `##` section then gets its own cell and a place in the page menu. These details are optional.

| Detail | Effect |
|---|---|
| `tip`, `tipNote` | The advice in the card beside the title, and the reason for it |
| `columns` | The title of the section whose `###` parts stand side by side. Use three parts. |

Link to a section by its heading in lowercase with hyphens, such as `#rules-for-every-file`. A `- [ ]` list becomes a checklist to tick. To draw the pages of a sample manuscript, use a code block marked `manuscript`. Write `[page break]` on its own line between pages and start a caption with `>`. See the [Formatting Guide](../apps/web/content/pages/guide.md) for an example.

### Search Engines

[seo.ts](../apps/web/seo.ts) holds the public address, https://manupub.com, and gives each page its canonical address and link preview. Markdown pages and posts get theirs, and a place in `sitemap.xml`, by themselves. A new React page must call `meta` with its own address and be added to the list in [sitemap.ts](../apps/web/app/sitemap.ts). The main pages and the first post have their own preview in `public/share`, listed in `seo.ts`; other pages use `public/share.png`. A post's `image` replaces either. Change a page's preview image when its heading changes. The same file holds the structured data: the organization, site and web application on the homepage (its price of 0 changes when downloads cost money), the article and breadcrumbs on posts, and breadcrumbs on Markdown pages. State there only what the page shows, and never add reviews or ratings that are not real. Posts name Manupub as their author. `robots.txt` blocks nothing. [Caddy](../deploy/Caddyfile) marks the sample pages and the reader as not to be listed.

## Local Backend

Run the setup above, install requirements-qa.txt, and configure the POI, OCR and EPUBCheck dependencies. Use a dedicated Redis server executable. On this Windows workstation the [Redis 8.12.2 MSYS2 archive](https://github.com/redis-windows/redis-windows/releases/tag/8.12.2) without the service was unpacked under .tools/redis. The ZIP SHA-256 was `885bbe7c561448d65b7330a74b173a215a9003ef6299eaf765d6e0f9f775c16a`. No Windows service is needed.

```powershell
$env:MANUPUB_TEST_REDIS = (Resolve-Path .tools/redis/Redis-8.12.2-Windows-x64-msys2/redis-server.exe).Path
python -m pytest tests/test_jobs.py -q
python -m examples.qualify_jobs
```

Both commands start disposable loopback Redis instances. Qualification starts the API over HTTPS with a temporary certificate, runs the standard worker and cleanup service, and writes out/jobs-qualification/report.json. It exits after verifying deletion. The tests also exercise the heavy queue. See [results and limits](QUALIFICATION.md#phase-11--backend-orchestration).

For a persistent local development session use trusted files only. Set MANUPUB_REDIS to a dedicated private Redis URL with append-only persistence enabled and MANUPUB_STORAGE to an absolute private directory reserved for these jobs. Use identical values and the same checkout for every process. Set MANUPUB_ORIGIN to the exact HTTPS origin, default https://localhost:8000. Set MANUPUB_LOCAL_TOKEN to a fresh random secret in the API process and supply it in the development upload form. Keep it out of client bundles. Start the following in separate terminals using your local TLS key and certificate paths.

```powershell
python -m backend.workers.runner standard
python -m backend.workers.runner heavy
python -m backend.workers.runner cleanup
python -m uvicorn backend.api.main:app --host 127.0.0.1 --port 8000 --no-access-log --no-proxy-headers --ssl-keyfile $env:MANUPUB_TLS_KEY --ssl-certfile $env:MANUPUB_TLS_CERT
```

Follow the [HTTP contract](API-SPEC.md#local-development-profile) for CSRF, session cookies and request examples. This local profile does not implement public Turnstile admission. Keep it off public networks.

## Verify

For a conversion change, run the tests that cover the uncommitted files. Use `--list` to see the choice first. Tools unpacked in `.tools` are found automatically.

```powershell
python tools/check.py
```

For the full setup and qualification:

```powershell
python -m pip install -r requirements-qa.txt
python tools/install_ocr.py
python -m pytest -q
ruff check backend tests examples tools
python -m playwright install chromium
python -m examples.qualify
python -m examples.qualify_pdf
```

Install POI and set EPUBCHECK_JAR before running the full integration suite. The Java tests otherwise skip. Qualification uses out/sample.docx, replaces synthetic samples under out/qualification and can use CHROMIUM_PATH for an existing Chromium executable. Keep QA-only dependencies separate from the application environment.

## Automatic Word Structure

Supported DOC files are converted to temporary DOCX files automatically. This runs locally without Word or a printer. Tables, images, lists and links are kept. Footnotes and endnotes in DOC files are kept and linked.

After the upload, Manupub analyzes the file and opens Format with Keep My Formatting selected when the book supports it. Picture books, comics and illustrated cookbooks in PDF start with Keep the Page Layout instead, as explained in [flowing text or fixed pages](CONVERSION-PIPELINES.md#flowing-text-or-fixed-pages). Keep My Formatting keeps source styles and explicit page boundaries while letting text flow across screens. Every genre design covers [43 categories of book elements](FORMATTING-ENGINE.md#genre-designs-version-3). Both paths keep a chapter number and its adjacent heading together with a single contents entry. A standalone empty Contents page can receive linked chapter entries.

Check the suggested title, author and language. Optionally add a cover, a title page or a copyright page. A live preview shows each change. Manupub handles structure checks and safe repairs automatically. Use Preview to check the reading order before downloading. Printed page numbers may change, and Word headers and footers are excluded.

## Word Chapter Review

Manupub compares repeated heading styles with nearby prose and checks the manuscript against its original contents. For Word templates, review flagged chapter starts under Chapters and Sections in Details. Tick an unchecked suggestion to include it, or clear a detected chapter to remove that boundary. Renaming changes the navigation label and keeps the text as written. These checks run locally. See the [Word benchmark](WORD-BENCHMARK.md) for measured results, limitations and commands.

## Optional Word Analysis

AI is off by default. The built-in English classifier works offline and requires no credentials. Generate a synthetic example and check its EPUB with the existing Java setup.

```powershell
python -m examples.ai_proof
python -m backend out/ai-proof/evaluation.docx out/advice.epub --language en --design fiction-hearth --ai local
python -m backend out/ai-proof/evaluation.docx out/chapters.epub --language en --design fiction-hearth --ai local --apply-headings
```

The first command reports AI suggestions only. The second permits additional AI-assisted chapter splits. Automatic preset rules run independently of AI. Check analysis.applied and analysis.review in the JSON report. The original file stays intact. See [AI settings and privacy](AI-ENGINE.md) for external processing and budget requirements.

## Private Windows Staging

Run the [staging exercise](../examples/qualify_staging.py) from the project root with the virtual environment active. Follow the [local backend](#local-backend) instructions for Redis, Java, EPUBCheck and QA dependencies. Install the Windows dependency from requirements.txt, build the web export, and put Caddy 2.10.2 on PATH. The local copy used for qualification is under .tools/caddy. Set CHROMIUM_PATH to an installed Chromium executable if Playwright has no matching browser. Use only the synthetic sample from examples/manuscript.py.

```powershell
python -m pip install -r requirements-qa.txt
$env:PATH = "$PWD\.tools\caddy;$env:PATH"
if (-not (Test-Path out/sample.docx)) { python examples/manuscript.py }
npm.cmd --prefix apps/web run build
python -m examples.qualify_staging
```

The [runtime tool](../tools/staging_runtime.py) copies the Word, PDF and OCR libraries and the language data in .tools/tessdata, so run tools/install_ocr.py first. It needs a JDK with javac on PATH to [adapt EPUBCheck's temporary image files](../tools/sandbox_checker.py) to the sandbox. It also loads every native file once, because Windows can hold each new one for about 25 seconds. The sandbox probe checks Word, OCR and both PDF editions.

The exercise starts a temporary HTTPS gateway and private services on random loopback ports. It does not use the development session on port 8012. It replaces Cloudflare responses with controlled fixtures and removes the stack on exit. Check the command exit status and local report at `out/staging-qualification/report.json` together. See [deployment](DEPLOYMENT.md) for the profile and limits. Never expose the exercise or the local development token to a public listener.

## Phase 14 Qualification

Use the private Windows staging environment above, including the built site and browser. The disposable AppContainer needs read and execute access to the JDK. Use a dedicated JDK directory with no private files. From the project root run

```powershell
python -m pytest -q tests/test_production_report.py tests/test_qualification_stack.py
python -m examples.qualify_production
```

The first sandbox startup can take several minutes on a new runtime. The runner checks isolation and validates a synthetic book inside the sandbox before timing 18 jobs. It writes the startup duration separately. Keep the printed directory under `out/production-qualification` private. See [Phase 14 testing](TESTING.md#phase-14-production-qualification) for the evidence checklist and optional cost calculation.

## Phase 15 and 16 Output Review

Use authorized local files and fresh output names. Keep reference editions separate from conversion inputs. The read-only comparison reports counts and normalized matches by spine position. It checks readable XHTML only and never decrypts resources. Inspect typography, spacing, images and every reported mismatch separately. See [the audit](OUTPUT-AUDIT.md).

```powershell
python -m backend out/input.pdf out/reflow.epub --layout reflowable --design fiction-hearth --language en --title "Book title" --author "Author" --remove-running-matter
python -m backend out/input.pdf out/pages.epub --layout fixed --fixed-dpi 108 --language en --title "Book title" --author "Author"
python -m backend out/input.pdf out/comic.epub --layout fixed --language en --title "Book title" --author "Author"
python -m examples.audit_outputs out/reference.epub out/reflow.epub
```

Use margin removal only after reviewing recurring print elements. Fixed PDF output automatically chooses layers or images and detects spreads and comic panels, and splits double pages. Add `--page-view spreads` to keep them whole. It defaults to 144 dpi and compresses artwork when needed. Choose a resolution explicitly to turn off the resolution and quality retries.

### PDF Preserve Fonts

Use the reflowable PDF command with `--design preserve` to recover eligible fonts automatically. The JSON report lists `fontFaces` by family, weight and italic style. A resource key means the face was embedded. A reason describes a fallback. Check the source font license before distributing the EPUB. Read the downloaded book with publisher fonts enabled for typography review. Other designs omit PDF fonts.
