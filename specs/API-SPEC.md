# Anonymous HTTP Contract

Development baseline derived from the example routes. JSON uses camelCase, timestamps use UTC ISO 8601. All {id} values refer to the same opaque job ID, including session deletion. Bind it to a secure anonymous cookie as specified in [security](SECURITY.md). Require an idempotency key on queued POST requests. Same key and payload replay the existing response within the session. Changed payload with the same key returns 409.

| Method and path | Request | Response |
|---|---|---|
| GET /api/capabilities | None | 200 with enabled inputs, maxBytes, draftIdleSeconds (renewable inactivity period of a draft), AI availability, target constraints and the session's currentJob snapshot when authorized |
| GET /api/contact | None | 200 with available, siteKey, browserToken and csrfToken. Does not renew a draft |
| POST /api/contact | name, email, topic (fix, customize, marketing or other), message up to 5,000 characters and turnstileToken for the contact action | 204 once Resend accepts the message, or 503 contact when it is not configured or fails |
| POST /api/upload | Multipart file, turnstileToken and allowExternalAi boolean | 201 job snapshot in uploaded and session cookie |
| POST /api/analyze | id, revision and optional language | 202 job snapshot. Starts validation and analysis |
| GET /api/analysis/{id} | Session | 200 with source facts, counts, metadata, recommended mode and reason, allowed combinations, warnings, review items and lastConfig for recovery |
| POST /api/cover/{id} | Multipart image and revision | 201 scoped coverId after image validation. Pictures over 2,560 pixels are reduced, and JPEG stays JPEG. Keeps the converted cover and the latest tries |
| GET /api/cover/{id}/{coverId} | Session | The stored cover picture |
| GET /api/style/{id} | Session, template and optional font per role | Rules of one design with those fonts, for the live preview |
| POST /api/convert | Configuration below | 202 new revision. Accepted only while awaiting configuration |
| GET /api/jobs/{id} | Session | 200 latest snapshot including active revision |
| GET /api/jobs/{id}/events | SSE with optional Last-Event-ID | 200 text/event-stream of snapshots |
| POST /api/jobs/{id}/cancel | revision | 202 cancellation requested. Poll until confirmed |
| GET /api/preview/{id} | Current ready revision | Sanitized HTML of a draft. A finished book has none, because the web app previews the EPUB itself. An optional revision rejects stale requests. Adding source=true returns extracted text sections when a verified baseline exists. Adding draft=true returns the analyzed book in every design, or with its own formatting when own=true, before conversion whenever settings can be changed. It holds one rendition and a style element with data-design for each template. |
| POST /api/jobs/{id}/ticket | revision and kind from epub or report | 200 short-lived scoped download token and expiresAt for an available artifact |
| GET /api/download/{id} | kind query and bearer ticket with session | 200 attachment named after the book title, private and no-store. Sending the EPUB deletes the job, so fetch the report first. The web app previews the downloaded EPUB in the tab |
| DELETE /api/session/{id} | Session | 204 after access revocation. Repeat safely |

## Conversion Request

```json
{
  "id": "job_example", "revision": 0,
  "mode": "apply_template", "template": "fiction-hearth",
  "metadata": {"title": "Tides", "author": "A. Lee", "language": "en"},
  "coverId": null, "toc": "auto", "autoRepair": true,
  "outputs": ["epub"], "decisions": [],
  "removeRunning": false, "chapters": {}, "chapterNames": {},
  "pages": ["dedication"], "pageText": {"dedication": "For Jo."},
  "fonts": {"title": "cinzel", "body": "lora"}
}
```

Use [mode and template IDs](FORMATTING-ENGINE.md). Require a template only for apply_template, otherwise null. Layout follows the chosen mode and route. Null coverId keeps any existing cover. Metadata may include publisher and ISBN. TOC is auto or preserve when available. The only supported output selection is ["epub"]. Each decision pairs issueId with a server-offered optionId. Reject unknown options, unresolved blocking reviews and stale revisions.

The optional `pages` list accepts unique IDs offered by template analysis. Use `title`, `copyright`, `dedication`, `preface`, `acknowledgments` or `about-the-author`. Send `pageText` as a map of selected IDs to nonblank text, excluding `title`. Accept a plain string or an array of blocks such as `[{"kind":"paragraph","align":"center","runs":[{"text":"For "},{"text":"Jo","marks":["italic"]}]}]`. Allow paragraph, bullet, ordered, quote and rule. Rules have empty runs. Optional alignment is left, center or right. A run may include an HTTP, HTTPS or mailto href. Preserve spaces inside runs. Allow only distinct `bold`, `italic`, `underline` and `strike` marks and reject line breaks within runs. Only a new `copyright` page may omit its text for compatibility with earlier clients. The complete JSON request remains subject to the 65,536-byte body limit. Store text in the job configuration for editing and include only the selected IDs in the report.

New analyses record `pageOptionsVersion` 4. The optional `existingPages` map supplies original text, optional `rich` paragraphs with supported marks and the section index, block start and count for editable source pages. The server determines replacements from selected existing IDs. For older jobs recover these fields from the verified stored book. When restoring an earlier template analysis that offered only title and copyright choices, use its detected roles and headings to offer the other missing sections. Use the same choices when validating conversion settings. Keep the stored analysis and draft unchanged.

Analysis returns layout with kind (text, pictures, cookbook or designed), fixed, pages and picturePages, following [the layout rules](CONVERSION-PIPELINES.md#flowing-text-or-fixed-pages). When fixed is true and preserve_layout is available, it is the recommended mode and comes first in modes. Analysis also returns chapters, a map from each reflowable mode to ordered rows of id, label and detected. The chapters object in a conversion maps offered IDs to true (starts a chapter) or false (ordinary text). Send only changes. For a Word template they become role corrections, and an explicit wordOverrides entry for the same block wins. The chapterNames object maps offered IDs to new contents names of 1 to 300 characters without control characters. Names for blocks outside the final contents have no effect. runningMatter is null or holds pages and example. Accept removeRunning only when runningMatter is present and the mode reflows text. The analyze language guides text recognition and hyphen repair. Without it, use the language stored in the file, then English.

fonts is null or an object with title, subtitle, author, headings and body. Each holds a [font ID](FORMATTING-ENGINE.md#google-fonts) or null for the template font. Accept it only with apply_template, and accept only complete families for body. GET /api/fonts/{file} returns one bundled font file for samples and previews. It needs no session, may be cached and allows any origin, because the sandboxed reader has none.

## Snapshot and Errors

```json
{"id":"job_example","revision":1,"sequence":12,"state":"generating","progress":null,"artifacts":[],"warnings":[],"error":null}
```

Progress is null or measured 0–100. Artifacts list kind, sizeBytes and revision. Warnings contain code, message and optional sourceRef. Error is null or an object with code, message, stage, retryable and optional field. The message explains the cause and the next step in plain language. Return the same error object under error for HTTP failures. Use 404 for unknown or unauthorized jobs, 409 for state conflicts, 410 for deleted or lapsed jobs, 413 for excessive size, 415 for unsupported type, 422 for invalid choices or locked input, 429 with Retry-After for limits and 503 for unavailable infrastructure.

Send SSE event job with sequence as event ID and snapshot as data. Ignore older sequences. On a gap or reconnect fetch current status, then resume events. Fall back to polling. Close streams at rest and reconnect on resubmission. GET /api/capabilities renews a draft awaiting configuration and the session cookies as described in [security](SECURITY.md#retention-and-observability). No stream or ticket may prolong retention.

## Local Development Profile

The [FastAPI application](../backend/api/main.py) is loopback-only for trusted samples. Configure the [development environment](DEVELOPMENT.md#local-backend). Public admission stays closed. See the separate private staging profile below.

1. Fetch capabilities over HTTPS. Keep the Secure, HttpOnly, SameSite Strict cookies and send csrfToken as X-CSRF-Token with the configured Origin on mutations. Provide Content-Length on requests with bodies. Upload one typed multipart file with allowExternalAi=false and the development secret in turnstileToken. There is no external token validation in this profile.
2. Use a fresh Idempotency-Key per analyze or convert operation. Keep the same key when repeating the identical operation. Analysis starts at revision 0. An accepted conversion increments the revision. Follow job events until rest, then fetch the analysis or current status. The latest 64 snapshots are replayable. Refetch status after a gap.
3. The web app omits optional overrides and uses the server default for automatic safe repairs. Inferred source warnings require no acknowledgement. A failed automatic repair blocks delivery. Use the modes, templates, cover flag, toc and reviewItems returned by analysis. Each blocking decision must name its issueId and one of its options. For DOC or DOCX a cover POST takes file and revision. A null cover uses the original baseline. For EPUB input always set toc to preserve. Omit metadata with a preserve mode, which repairs the package. Supply metadata with apply_template, which analysis offers only when the whole book can be read. For generated books provide title, author and language. English is the initial local suggestion. Fixed pages are offered for PDF or existing fixed EPUB only.
4. Request outputs ["epub"]. Use a ticket for epub or report and send Authorization with the Bearer scheme plus the returned token. Tickets expire after at most 60 seconds. The sandboxed preview embeds local raster images, strips active markup and external references and uses generated styles only. Native preview is a reading aid without original CSS.
5. Cancel an active job with its revision. Cancellation, failure and delivery delete the files, so a retry or a change of settings starts with a new upload. DELETE the session to end a draft early. A short-lived tombstone lets the owner repeat deletion and receive 410 on later reads.

## Loopback Browser Profile

The web launcher enables MANUPUB_LOCAL_WEB=1 and serves the static export at /. With a configured local secret, loopback peer, loopback origin and matching Host, capabilities also returns a browserToken derived from the CSRF cookie. The UI sends this in the development turnstileToken field. The server secret stays outside the bundle. Other clients receive a null browserToken. The interactive launcher uses Chromium's localhost exception for Secure cookies over HTTP. Automated qualification uses temporary HTTPS. Never expose this development admission mechanism through a proxy or public listener.

## Private Staging API

Staging capabilities return admission=turnstile, a public siteKey, a null browserToken and DOCX and EPUB inputs. The web client requests an upload challenge after file selection. The server posts the response to [Cloudflare Siteverify](https://developers.cloudflare.com/turnstile/get-started/server-side-validation/) and checks success, the configured hostname and the upload action. Failure denies admission. The [qualification harness](../examples/qualify_staging.py) supplies deterministic responses in its disposable test process. Normal API startup uses the network adapter.

A 429 indicates a rate, session or queue constraint. Unavailable workers, storage pressure and incomplete readiness block new work with 503. Existing jobs can still be read or deleted when capacity is low. See [deployment](DEPLOYMENT.md#private-windows-staging) for private health probes.

## PDF Structure Analysis

PDF analysis includes a server-generated `fixedPlan` identifying the image or advanced engine. When inspection succeeds it includes candidate layer pages, panel pages, complex pages, direction and first page side. Send the ordinary `preserve_layout` request without engine or panel options. `fixedPlan.spreadPages` lists double pages that the export splits in two unless it finds comic panels on them. When it lists any, `pageView: "spreads"` keeps them whole. The default is `single`. The report lists those it split in `splitPages`. The worker uses the verified analysis or recomputes it for an older draft. The report records the actual `fixedEngine` as `image` or `advanced`. For layered exports, `advancedLayout` records layer pages, pages with letters drawn as shapes (`outlinedTextPages`), live text and embedded font counts, spread metadata, panel rectangles in viewport pixels, image-only pages, painted text, font substitutions and page fallbacks. The web preview uses only rendered PDF images.

Reflowable PDFs include `elementCounts`, `evidence` counts for matched hints and `pdfFindings` with a code, count, first block ID and message. Check `warnings` for page-specific extraction issues. Both reflow modes offer the same chapter choices. An unchecked row with `reviewReason` is a suggestion. Word-only probabilities and role overrides do not apply. Fixed layout keeps its own navigation.

```json
{"id":"section-2-1","label":"Low Tide","detected":false,"reviewReason":"Matches a printed contents entry. Check whether this starts a chapter."}
```

Send `{"chapters":{"section-2-1":true},"chapterNames":{"section-2-1":"Low Water"}}` as part of the conversion settings to accept and rename this entry. PDF reflow QA reports final element counts.

`imagePages` lists the original page numbers kept as pictures in a reflow. These and chapter suggestions require no review decisions. A successful rebuild from original blocks adds the warning `pdf_rebuilt`. When only original pages can be offered, analysis selects `preserve_layout`.

The PDF report gives the actual `layout`. A publication fallback includes `pdf_fixed_recovery` in job warnings and records requested and applied options separately. For example, these fields can appear in the report after a comparison failure.

```json
{"layout":"fixed","recovery":{"reason":"content_check","method":"original_pages"},"requestedOptions":{"mode":"apply_template"},"options":{"mode":"preserve_layout"}}
```

## Word Structure Analysis

Word analysis includes `scoreBasis: "synthetic-word-v1"`. A `wordReview` row has a nullable `score` for its proposed role and qualitative confidence. An optional `candidate` describes a separate decision about adding a chapter. Both scores are fractions from the [local reference set](WORD-BENCHMARK.md). For example, a line can remain a body paragraph while also being offered as a chapter.

```json
{"pattern":"contents_single","patternScore":0.7867,"action":"suggest","reason":"Matches a contents entry, but its level is uncertain."}
```

Actions are `apply`, `apply_review`, `suggest` or `keep`. In `chapters.apply_template` a row with `reviewReason` starts checked for `apply_review` and unchecked for `suggest`. Accept a suggestion with `chapters` set to `{"block-id":true}`. A `chapterNames` entry can rename the selected navigation label. Unchanged choices require no override.

Analysis and template QA include `wordFindings` from the original interpretation. Each item has a stable `code`, a `count`, the first affected block `id` when available, and a generic `message`. Analysis also adds the code and message to `warnings`. Findings contain no source excerpts.

Word analysis returns confidenceCounts, wordRoles and wordReview. Each suggestion has an id, role, confidence, reason, editable flag, optional region and a whitespace-normalized excerpt of up to 120 characters. Treat these excerpts as manuscript data. Conversion accepts an optional wordOverrides object mapping up to 1,000 editable block IDs to offered roles. Reject nonempty changes outside DOC and DOCX template mode. Validate the job, revision, stored analysis, targets and choices. Omitted or empty changes restore automatic classification. lastConfig retains submitted choices. Template QA includes the original confidence counts, substitutions and final element counts without review excerpts.


DOC and DOCX analysis includes wordLayout, regions and typography. A detection can include position with its Word section, source ordinal, region and boundary evidence. The Word QA report also includes wordLayout. Region numbers refer to explicit content boundaries and cannot be used as printed page numbers.

Word analysis and template QA return elementCounts keyed by presentation role. Include opening and body paragraphs in counts only to limit response size. Word analysis returns presetSections and detectedElements alongside original counts. Each detection contains id, sourceRef and role. The template QA report includes detectedElements when populated. Metadata suggestions remain editable. Detection runs locally without an external provider.


## Compact Local Analysis

GET /api/analysis/{key}?compact=true omits wordReview, wordRoles and detectedElements. The full response is unchanged by default. Editable short Word rows may carry a document-local similarGroup based on role, typography and boundary. structureProfile counts styled and detected starts and suggestions. ocrReview includes count and up to 100 locations in PDF points with OCR confidence. The reflow report includes sourceInventory.

ocrReview.words holds up to 40 small pictures of uncertain scanned words with the text that was read. pageKinds counts PDF pages by content. Each wordReview row has sourceStyle, the style name in the upload. The QA report includes [fidelity](VALIDATION-REPAIR.md#comparison-with-the-original).
