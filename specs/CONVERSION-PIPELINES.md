# Conversion Routing

Detect actual file structure before selecting an adapter. Analysis returns supported mode and output combinations with reasons. Recheck eligibility on submission. The first pass gathers enough evidence to recommend a route. Build additional representations only on demand.

| Source | Primary path | Escalation or failure |
|---|---|---|
| DOC | Read legacy binary prose with Apache POI HWPF. Carry supported paragraph names, outline levels, list markers and resolved run formatting into a temporary DOCX. Use the [shared Word rules](FORMATTING-ENGINE.md#automatic-word-structure) on that copy. Never start an office application or contact printers. | Record normalization warnings. Original character style names may be unavailable. Text boxes move to the end with a warning. Import matched simple footnotes and endnotes as plain text with a warning. Request DOCX for unsupported note fields, objects and unresolved anchors. |
| DOCX | Read paragraphs, runs, styles, numbering and tables with python-docx. Resolve inheritance, relationships, notes, drawings and unsupported high-level structures with lxml. Produce Book JSON. | [Simplify](#simplified-word-features) rich features, keep their text and warn. Stop only when text cannot be read reliably. |
| Text PDF | Extract Docling word cells, coordinates and bitmap bounds. Check page sizes before rendering. Infer paragraphs, columns, headings and recurring page furniture. Rejoin line-end hyphens and paragraphs split across pages. Keep web links, underlines and ruled tables. | Render an ambiguous page in place. Keep reflow available while readable text remains and the book fits the processing limits. When no reliable reflow survives, select original pages automatically. |
| Scanned or mixed PDF | Identify pages or regions without usable text. Use OCR for those regions on reflow. Merge by position without duplicating an existing text layer. | Flag uncertain recognition. Page rendering can bypass OCR for visual preservation with a searchable-text warning. |
| Complex PDF | Preserve verified geometric column order. When configured, compare the text sequence with local Docling Heron and report disagreement or incomplete review. Table reconstruction remains unqualified. Prefer fixed layout for highly positioned designs. | Escalate ambiguous regions only under [AI policy](AI-ENGINE.md). Never guess a reading order silently. |
| EPUB | Inspect container, package, manifest, spine, navigation, styling and resources. Validate before changes. | Keep the native route by default. Offer [templates](#restyled-epub) for reflowable input that can be read in full. Reject locked inputs. Report unrecoverable damage. |

Read Word pagination from stored file records only. Keep section settings and explicit boundary evidence on the baseline for [preset interpretation](FORMATTING-ENGINE.md#automatic-word-structure). Do not import the cached values of running headers or footers as body paragraphs. Warn before excluding margins.

## Flowing Text or Fixed Pages

Most books should flow. Suggest fixed pages only when the look of the whole book matters more than resizable text. [layouts.py](../backend/layouts.py) decides from the pages alone. File names and metadata are never evidence.

For each PDF page measure the share covered by pictures, the native words, the words recognized inside pictures and recipe vocabulary. A page is visual when pictures cover at least 35% of it and it has fewer than 80 words, or when its text could not be put in order.

| Result | Evidence |
|---|---|
| pictures | At least half the pages are visual, with fewer than 80 words a page on average. Picture books and comics. |
| cookbook | Recipe words on at least a fifth of the pages, and pictures on at least a quarter. |
| designed | At least half the pages are visual, with more text. Magazines and textbooks. |
| text | Everything else, including novels with maps or plates, recipes without pictures and scans of ordinary text pages. |

The first three select Keep the Page Layout by default. All eligible modes stay available. Word has no pages to measure, so count its pictures, words and recipes and advise a PDF copy. Word never produces fixed pages. An EPUB is fixed when it declares so through rendition:layout, most of its spine items, the Kindle fixed-layout entry or the Apple display options.

The thresholds are provisional. They were set on synthetic books, and recipe words cover English and the main words of five other languages.

## Three Representations

1. **Reflowable** uses [Book JSON](BOOK-SCHEMA.md). Apply a template or map source styles. Emit semantic chapter XHTML, CSS, linked resources and navigation. Word uses this path unless a separately qualified layout renderer exists.
2. **Fixed layout** keeps one viewport per PDF page and the original page order. Use verified bookmarks for the contents when there are at least two in page order. Include a separate page list in that case. Mark a complete image of page one as the cover. Select [live layers or page images](#advanced-fixed-pages) automatically. A failed reflow still recovers with original page images. Neither route applies paragraph templates.
3. **Native EPUB** retains the package graph, original version, layout, styles and IDs. Patch a working copy only for requested edits and verified repairs. Preserve formatting for reflowable input or preserve layout for fixed input. Do not rebuild through Book JSON unless the author chooses a template.

For new packages write the uncompressed mimetype entry first, container locator, OPF metadata, manifest, spine, navigation, XHTML, CSS, cover and referenced assets. Generate EPUB 3. Preserve native navigation conventions when repairing older packages.

### Advanced Fixed Pages

Analyze every PDF for fixed output during upload, independently of the choice between flowing text and fixed pages. Prefer advanced output if any page has eligible visible text or separable illustrations, if comic gutters are detected or if the PDF specifies facing pages or right-to-left progression. Ordinary scans, invisible OCR layers and flattened art without these features stay on the image route. The command line runs the same analysis at conversion. Neither interface asks the author to pick an engine.

In a mixed book, use live layers only on suitable pages. Keep failed pages as whole images with available native words behind them for search. On a page with live text, place only the words left in the artwork in that hidden layer, so search finds each word once. Web links do not stop a page from using live text, but they are not clickable in fixed output. A link with its own appearance, or any other annotation, keeps the whole page image. When no advanced feature survives verification or layered artwork cannot fit the package budget, retry as an image edition. Count the package budget after compression. Building layers may take 150 seconds, and less for books over 600 pages. Pages reached after that become compact page images with searchable words, so a long book still finishes within the worker’s 300 seconds. The final edition must pass the normal checks.

For PDF input only, [the layered exporter](../backend/pdf/advanced.py) emits XHTML with inline SVG, one scene per page. Keep visible, horizontal Latin text as selectable runs at the PDF glyph origins, with the original fill color and size. Embed matching, usable TrueType or OpenType faces only when their permission flags allow it under the existing PDF font policy. Repair supported subset character maps from explicit Unicode mappings. Use reader equivalents for unembedded standard Latin fonts and report affected pages. When a font cannot be embedded or its letters are stretched, draw the letters as SVG shapes from the outlines PDFium reads and add the words to the hidden search layer. Copy no font file. Render the shapes alone and compare them with the same letters in the PDF, allowing one pixel for smoothing. If a line differs, keep only that line in the artwork. Use no shapes on the page if that does not settle it. Ignore text objects that hold only spaces once a render proves they print nothing. Scans and lettering already drawn as paths stay pictures.

Preserve paint order across text, bitmap illustrations and transparent raster groups. Keep unsupported effects, complex scripts, nested forms and restricted type in the artwork. Compare isolated PDF layers recomposited on white against the reference before replacing eligible runs with live type. Keep the complete page image when separation fails or exceeds the worker budget. Record exceptions by page. This comparison checks isolation. It cannot predict a reading app’s font rendering. No editable source vector or original authoring layer names are promised.

Follow the PDF’s facing-page metadata, first side and reading direction. Otherwise display single pages. Split double pages by default, because reading apps join single pages but do not part wide ones. At least half of the PDF’s pages must be wide. Either a page half as wide, such as a cover, must show that the others are double, or words must stand on both sides of the middle on at least half of them with no line over it anywhere. Keep a page whole when a line of text crosses its middle, when it is the first page or when it has comic panels. Other wide pages stay intact. The author can choose Double Pages to keep every double page whole. Each half becomes its own page marked as the left or right of a pair. Both show the same stored pictures through a shifted window. Set `rendition:spread` to `auto`, which [Apple Books](https://help.apple.com/itc/booksassetguide/en.lproj/itc2cf4d26eb.html) and [Kobo](https://github.com/kobolabs/epub-spec) both accept. For illustrated pages with fewer than 80 live words and no recipe signals, look for [comic panels](../backend/pdf/panels.py) at reduced resolution and confirm them again at export size. The detector looks for 2 to 16 substantial rectangular panels separated by light gutters. When 12 or more words stand beside the artwork instead of on it, treat the page as a captioned catalog and add no panels. Order each row in the book’s reading direction and use local fragment links and CSS to zoom and return. Ambiguous layouts retain the full page. The EPUB contains no scripts.

### Restyled EPUB

[The EPUB reader](../backend/epub_source.py) turns a reflowable package into Book JSON when the author applies a template. The result is a new EPUB 3. The upload stays unchanged and Preserve formatting stays on the native route.

- Read the spine in order. Start a new section at a level 1 heading that the contents list names. Treat a paragraph that matches its contents label word for word as a heading.
- Keep text, emphasis (from tags and simple CSS rules), links, notes, lists, tables, captions, pictures, the cover, title, authors, language, publisher and ISBN. Restore the element roles that Manupub writes as class names.
- Drop the old fonts, colors and spacing, because the template replaces them.
- Warn before conversion when links lead nowhere, pictures act as links, or the contents page, printed page list, description, subjects or contributors would be left out.
- Compare every visible character of each page with the resulting blocks. Offer no template, and say why, for media, formulas, scripts, vector drawings, custom list numbering, picture-only books or any text mismatch. Fixed layout input stays on Preserve layout.

All paths converge at [QA](VALIDATION-REPAIR.md). Publish only checked EPUB files and their QA reports.

## Reviewed Print PDF Reflow

Omit verified blank print pages with a warning. Preserve dense first-page cover artwork, separated outlined title artwork and isolated closing rules as images. Review inferred cover and title alternatives. Keep pages with other complex graphics as full-page pictures in reading order. Check recurring alternating headers and folios before opting into removal. Use recurring full line width only as evidence of paragraph boundaries in justified single-column prose. Retain raised ordinal suffixes in their original order. See [audited limits](OUTPUT-AUDIT.md).

Recognize a folio and title above an isolated thin top rule. Report omitted rules and require repeated evidence plus explicit removal for running text. Retain a large illustration below a short centered display heading with an image review warning. Check for additional text in those images during review. Keep Docling character normalization disabled. Where Docling still flattens quotation marks, restore glyphs only when surrounding text unambiguously identifies the original PDF character. Use the local PDF text layer for this check and retain Docling reading order.

### Publication Details

Group adjacent aligned imprint lines into paragraphs with explicit line breaks. Separate the revision date and retain contact emphasis. Close a spurious gap after a www. prefix only when a domain follows. Recognize labeled ISBN rows followed by bracketed edition names and keep the number and edition together in each table row. Keep unclear rows as text. Preserve the PDF address, ordering copy, identifiers and revision date even when the editorial reference differs. Compare the resulting text and verify cell order separately.

## Simplified Word Features

The [simplifier](../backend/word_simplify.py) works on a private copy before extraction. It accepts tracked insertions, omits deletions, comments and hidden text, unwraps content controls and saved field results, writes equations as plain text, and moves pictures and text boxes beside their paragraph. Each kind of change adds one changed_* warning, which the web app shows after analysis. Unconvertible drawings, linked pictures and unsupported picture formats are left out with a warning. Text is never dropped without one. A dropped initial, which Word stores as a paragraph of its own, returns to the start of the word it opens. A cropped picture is cut to its visible part, so hidden edges never reach the book.

## PDF Page Text

Read the pages once, then [assemble](../backend/pdf/reflow.py) the book with and without repeated headers and page numbers. Both versions share block IDs. Removal is on by default in the web app when a header or page number clearly repeats, and stays an explicit option in the CLI. Report the page count and one example so the author can decide.

Both plain and formatted PDFs go straight to Book JSON. [PDF evidence](../backend/pdf/evidence.py) matches ordered top-level bookmarks to a unique visible line on the destination page. Simple tagged headings, paragraphs, captions and quotations can identify an entire line through its page and marked-content ID. Ignore unsupported mappings. Conflicts with an explicit paragraph tag or duplicate matches prevent a bookmark promotion. Never insert text from navigation or tags.

[Manuscript reconstruction](../backend/pdf/structure.py) protects opening pages, chapter labels, scene markers, contents entries and likely headings before joining lines. Repeated double spacing, short final lines, indentation and sentence endings guide paragraph breaks. Keep inferred inset verse lines separate with explicit breaks. Lines on the prose margin or centred on the page count as verse only when most of them end although the next word would still fit, and their wording passes [verse detection](FORMATTING-ENGINE.md). Return a dropped initial to its word before reading order is judged, and use the word list to decide if it is a word of its own. A continued sentence can cross consecutive pages or columns when type size and indentation agree. Flag uncertain splits. Treat a single empty box, rule or shaded background as decoration and warn. Reconstruct numeric rows with stable column alignment on at least four consecutive rows. Rebuild rows of short words when at least three share their columns and leave far more gap than text. Never treat a printed contents list as a table. Cells may run over several lines when rows stand clearly further apart. Join a table with the one opening the next page when their columns agree. Order columns separately above and below full-width lines. Read the word Chapter, a number below it and a wrapped title as one heading. On scans, three pages that open with a large short line support each other as chapters. When reading order fails in one part of a page, keep that part as a picture with its words as alternative text and let the rest flow. Keep the whole page as a picture only when most of it is unclear.

[Hyphen repair](../backend/pdf/hyphens.py) uses a local dictionary and the vocabulary of the book. Prefer a compound printed intact elsewhere, including one with a nonbreaking hyphen. A confirmed split word can bridge an indent on the next page. Keep uncertain hyphens, including unfamiliar names, and keep unclear paragraph boundaries separate. Report the affected pages without logging source words.

Consolidate identical native cells only when the text, font, size and bounding box match exactly on the same page. Retain distinct repetitions and keep their line boundaries. Disable margin removal if it would take all the readable text. If grouping loses or duplicates a native word, restore the entire affected page as one picture and continue. The share of visual pages influences the default layout, never the availability of otherwise valid reflow.

Use [checked recovery](VALIDATION-REPAIR.md#repair-decisions) for a mismatch after grouping. The web app and CLI share [publication and fallback](../backend/pdf/conversion.py). If reflow cannot be established during analysis, the web app preselects the original page layout. The CLI can make the same substitution when automatic repair is enabled.

## Covers and Accessibility

An uploaded cover becomes cover.xhtml, first in the reading order, unless a block already shows it. It replaces a page that only shows the file's own cover. Every new package declares schema.org access modes, features, hazards and a summary. Claim alternative text only when every meaningful picture has it. Fixed pages declare visual access as sufficient, and textual access when the printed words are included.

Fixed layout starts lossless at 144 dpi. If the page pictures exceed 48 MB it retries as compressed pictures at 144, 108 and 96 dpi and warns. An explicit --fixed-dpi is never changed.


## Local Extraction Checks

Read DOCX language in the extraction pass. Resolve list counters, restart values and supported native heading prefixes before navigation. Instances of one definition share counters until an instance sets its own start. A level linked to a paragraph style outranks the level in that style. A heading with no typed text keeps a generated label that contains a word, such as Chapter 1. Cross-check literal Word XML after field and revision selection against extracted text, excluding generated labels and note references. A hidden run limits the global check. Merged cells can change traversal order. Check picture counts after simplification. These checks do not independently verify every simplification. The local POI installer precompiles the Java reader and the launcher falls back to Java source when stale.

For scans, reuse one Tesseract instance per language per document, clearing recognition state between regions. Retry low-confidence bounded regions with local contrast normalization. Try the page upside down or on its side when recognition stays weak or its word boxes stand upright. Set MANUPUB_OCR_EXTRA_LANGUAGES to at most two installed Tesseract codes joined by a plus sign, such as fra+deu, to read them alongside the book language. Compare the remaining ink with the local paper shade. Ignore dust, thin rules and shadows at the page edge. Crop a drawing with its labels and let the prose around it flow. Keep the whole region as a picture when unread text remains or most words belong to the drawing. Reject a reflow that loses a clearly spaced boundary between words. Link bracketed numbers, raised numbers and note symbols to small notes on the same page, and numbers to a closing Notes section when each number is used once. Return the last lines of a note from the foot of the next page. Nested bookmarks inform navigation in both layouts. Write page rotation into a private copy, unless the page has annotations. Only use three-column flow when continuous gutters and multiple prose rows agree.
