# Book JSON v1

This internal contract covers reflowable extraction only. Pydantic models must reject unknown versions, unknown fields, dangling references and invalid combinations before formatting. Keep the extracted instance immutable. Apply classification, metadata and design choices as overlays.

## Minimal valid example

```json
{
  "version": 1,
  "source": {"format": "docx", "id": "src1"},
  "metadata": {"title": "Tides", "author": "A. Lee", "language": "en"},
  "styles": {"s1": {"sourceName": "Opening", "wordStyle": "heading 1", "alignment": "center", "sizePt": 24}},
  "sections": [
    {"id": "c1", "role": "chapter", "sourceRef": "word/document.xml#p1",
     "blocks": [
       {"id": "b1", "type": "heading", "level": 1, "style": "s1",
        "sourceRef": "word/document.xml#p1", "runs": [{"text": "One"}]},
       {"id": "b2", "type": "paragraph", "sourceRef": "word/document.xml#p2",
        "runs": [{"text": "A "}, {"text": "quiet", "marks": ["italic"]}, {"text": " sea."}]}
     ]}
  ],
  "assets": [],
  "toc": [{"label": "One", "target": "b1", "children": []}],
  "warnings": []
}
```

## Field rules

All root keys above are required. Arrays retain order. IDs are stable nonempty strings unique across sections, blocks and assets. Source references point to original paragraphs or page regions. Multiple objects may share provenance. Store normalized DOC references with a mapping back to the original job source.

| Record | Contract |
|---|---|
| source | id and format from doc, docx, pdf or epub. Optional pages with number, widthPt and heightPt for traced layout evidence. |
| metadata | title, author and language are strings or null at extraction. Optional publisher, ISBN as a string and coverAssetId. Resolve missing required details before generation. A cover that no block shows gets its own first page in the EPUB. |
| styles | Map keyed by style ID. Keep sourceName as supplied. Optional wordStyle records the resolved Word name when it differs from the case-folded source name, for example a custom style based on Heading 1. Optional fontFamily, sizePt, alignment, indentPt, leftIndentPt, rightIndentPt, color, allCaps, beforePt, afterPt and lineHeight as a ratio. Resolve inherited properties first. Missing means unspecified. Zero is explicit. |
| sections | Ordered records with id, sourceRef, role (front, part, chapter or back), blocks and optional nested sections after the blocks. |
| blocks | Require id, sourceRef and type. Optional style ID and bounds in page points. Book Pages edits can set pageAlign to left, center or right. Heading requires level 1–6. Heading, paragraph, quote, verse, caption and note carry ordered runs. A sceneBreak may carry source runs or an assetId. |
| runs | Each holds literal text or an explicit break flag, exclusively. Optional marks from bold, italic, underline, strike, smallCaps, superscript and subscript. Optional style, target for an internal ID, safe href for an external link or noteId for a note. Preserve spaces and Unicode. |
| compound blocks | A list has ordered boolean, optional numbering (lower-alpha, upper-alpha, lower-roman or upper-roman) and items of block arrays. A table has rows of cells with blocks, positive rowSpan and colSpan and header boolean. Optional borderless marks a table that Word shows without lines. An image has assetId, optional captionId and optional widthPt, the displayed width in points. Omit widthPt when the picture fills the text width or its size is unknown. |
| assets | id, sourceRef, private storage key, mediaType, decorative flag and nullable alt text. Optional pixel dimensions. Do not embed external retrieval URLs. |
| toc and warnings | TOC nodes carry label, target and children. Warnings carry code, sourceRef and message. |

Validate positive dimensions, acyclic hierarchy, target types and resource existence. Never flatten an unknown object to empty text. Keep its source reference and require review if no faithful mapping exists. Compare serialized round trips for order, run boundaries, significant whitespace and links. Version breaking changes explicitly and retain fixtures for each supported version.

### PDF font resources

The optional fonts list defaults to empty. Each record identifies a family, weight (300, 400 or 700) and italic flag. Accepted faces have a SHA-256 resource key ending in .otf or .ttf. Unavailable faces carry a reason. Keep bytes in the private resource map and check the digest on restore. The worker defers font collection to PDF Preserve generation. Font resources are separate from image assets and image counts.

PDF reflow also uses the existing optional `wordRole` vocabulary for recognized manuscript elements. Keep `source.format` as `pdf`, the PDF style key, source reference and starting bounds. Leave Word pagination fields unset. A reconstructed stanza uses a `verse` block and explicit break runs. Chapter corrections update headings and adjacent opening roles on a copy.

### Word preset roles

Optional source.wordLayout records Word section starts, numbering formats and restarts, different first pages, vertical alignment and counts of manual breaks, paragraph breaks before, saved wraps, header and footer parts and page fields. Legacy DOC indicates combined margin content via legacyMargins. It passes through a normalized DOCX.

`source.wordLayout.extraBreaks` counts additional consecutive manual page breaks before content resumes. Omit zero. Two successive manual breaks count as two `manualBreaks` and one `extraBreaks`. This evidence can warn about possible blank pages without estimating physical pagination.

Optional wordPosition records the one-based top-level source ordinal (paragraph), section and content region, plus blanksBefore, renderedBefore and any explicit boundary (manual, before or section). Inline splits share the source ordinal. Regions count nonempty spans between explicit breaks. Physical page coordinates remain unknown.

An ordered decimal list may have a `listMask` such as `(2.%1)`. The parent ordinals are resolved numbers. Replace the single `%1` with the current ordinal starting at `listStart` or 1. Only decimal digits, periods, parentheses and the placeholder are permitted. The EPUB keeps native ordered lists and adds the resolved label to each item for readers supporting custom markers.

Optional wordPosition.contentsEntry identifies a cached Word contents row. Style.leftIndentPt retains paragraph inset separately from first-line indentation. The optional wordRole on a derived Word block identifies a preset presentation class. Omit it when unset. Keep the baseline unchanged. The original sourceRef and ordered runs survive section changes.

The optional title-page sequence is `book-title`, `subtitle`, `tagline`, `author-name`. The tagline holds a separate introductory line and never supplies author metadata. A `chapter-subtitle` may sit between `chapter-title` and `opening-paragraph`. Both subtitle roles and the tagline retain their original runs and do not start sections.


## Source accounting

Source.inventory optionally holds integer counts from extraction. Word records raw XML counts, normalized drawing counts, generated heading counts and checked text length when applicable. PDF records counts for native cells, recognized words, retained pictures, image pages, removals and hyphen joins. Block.listStart optionally specifies the first ordinal of a continued or restarted ordered list.
