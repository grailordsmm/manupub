# Quality Gates and Repair

Inventory the source before transformation. Keep expected content independent of generated markup. For native packages capture an initial EPUBCheck report before edits. For every candidate check the actual packaged bytes.

| Gate | Evidence and pass condition |
|---|---|
| Technical | EPUBCheck completes with zero errors or fatal findings. Verify container, manifest, spine, XHTML, CSS, navigation, media declarations and links. Record warnings. A validator crash is a failure. |
| Content | Compare ordered source and output text, chapter boundaries, scene breaks, images, captions, tables, note links and returns. No unexplained insertion, duplication, omission or reordering. |
| Formatting | Compare semantic marks, verse whitespace, block roles, heading levels and mapped styles against the chosen mode. Check image dimensions and table integrity. For fixed pages compare count, geometry, clipping and visual samples. |
| Compatibility | Check output profile, navigation, fonts and supported reader behaviors. Identify unsupported features without asserting store acceptance. |

Normalize only documented differences such as line endings and equivalent Unicode composition for comparison. Preserve the original strings. Separate generated navigation and approved metadata from manuscript text. Never collapse meaningful spaces. For OCR and image-only PDF pages report verification limits and offer review without blocking a checked result.

## Repair Decisions

Before packaging a reflowed PDF, compare the original extracted line inventory with Book JSON in reading order. Include table cells, the marks and web link on every non-whitespace character, and each picture ID at its position in that sequence. Permit only the counted line-end hyphen removals. This verifies reconstruction after text extraction. It cannot establish OCR accuracy or prove that a geometric reading order matches the author's intention.

On a mismatch, discard the candidate and rebuild once from the original ordered blocks. Keep printed breaks and skip discretionary joins and further structural inference. Run the same comparison again. Use original pages when no verified model remains. Chapter suggestions, numbering gaps and uncertain breaks never require a response.

With automatic repair enabled, a generated PDF reflow that fails its packaged comparison or exhausts EPUBCheck repairs gets one fresh fixed-layout attempt. Confirm the PDF still has the baseline source ID before rendering. Run EPUBCheck again and verify page hashes, sequence, dimensions and navigation. Publish only a passing edition. Never substitute a changed source or bypass a failed final check. The repair limit below applies separately to each candidate.

- Check a generated EPUB against Book JSON character by character, including marks, links, IDs, classes, file names and the exact stylesheet.
- Keep the DOCTYPE when a repair rewrites a file, and ignore it when comparing content.
- With autoRepair enabled, fix deterministic packaging, MIME declarations, missing manifest entries for known assets and uniquely resolvable references. Repair IDs only when every inbound target is known. Report each change.
- Apply unambiguous style repairs with evidence. Ask before changing uncertain style mapping, reading order, navigation hierarchy or anything that could affect content. Show proposed differences. Never remove content to clear an error.
- Work on a separate candidate. Development default is at most two repair passes. Stop earlier if findings repeat, no progress occurs, content changes unexpectedly or repair is disabled. Revalidate after every pass. Reject regressions.
- Send reviewable problems to configuration. Fail unrecoverable or still-invalid packages with a suggested corrective action. Keep the diagnostic report available to the session when safe.

The report records job revision, route, versions, selected options, source and output counts, each gate result, issue severity, code, file and line or object reference when known, repair history, unresolved differences, approvals and per-output outcome. Exclude manuscript excerpts and secrets.

## EPUB Authoring Target

Use the [EPUB 3.3 Recommendation](https://www.w3.org/TR/epub-33/) as the published baseline for generated books. Track the [EPUB 3.4 draft](https://www.w3.org/TR/epub-34/) and its [editor’s draft](https://w3c.github.io/epub-specs/epub34/authoring/). Both require the OPF package version value 3.0. Check the first uncompressed mimetype entry, container, identifier binding, title, language, modification time, resources, spine order, navigation and XHTML. Keep native EPUB repair version-preserving.

The 18 December 2026 Candidate Recommendation Draft classifies rendition:spread as outdated but conforming. The fixed PDF writer still uses none for single-page presentation. The reflow writer omits that property. Recheck draft changes before claiming 3.4 support. EPUBCheck and rendering samples provide separate evidence. Neither demonstrates complete 3.4 or accessibility conformance. Check meaningful image alternatives and actual reading systems independently.

## Comparison With the Original

The [source check](../backend/source_check.py) reads the upload again without Book JSON: raw XML for DOCX, the binary piece table instead of Apache POI for DOC, and pypdf instead of Docling for PDF. It compares letters and digits with the finished EPUB in reading order, and counts pictures in DOCX. The report's fidelity.status is match, explained, review or unavailable. Explanations cover hidden or unsupported Word objects, removed running text, pictured regions and pages the author replaced. An unexplained difference adds the source_missing warning with paragraph or page numbers, never book text. It does not block delivery, because the second reader can also be wrong. The DOC reader cannot see pictures or tell which text is hidden. EPUB uploads report unavailable. Spacing, emphasis, links and PDF pictures are outside this check. PDF reading stops after 20 seconds and reports how many pages it covered.
