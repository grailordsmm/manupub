# Formatting engine

Inspect style consistency, heading levels, font changes, indentation, whitespace, page geometry, columns, object anchors, repeated headers, folios, ornaments, tables and notes. Record evidence for each recommendation. Raw prose usually suits a template. Styled novels and poetry favor preserving formatting. Illustrated pages and magazines favor preserving layout. Suggest reviewed reflow for print novels.

## Exactly three modes

| API mode | Behavior |
|---|---|
| apply_template | Use the selected template for document design while retaining semantic structure and inline emphasis. Smart Format suggests one eligible template with a reason. Also open to [EPUB input](CONVERSION-PIPELINES.md#restyled-epub) that can be read in full. |
| preserve_formatting | Resolve source styles into semantic classes and reader-compatible CSS. Preserve native EPUB styles on the native path. |
| preserve_layout | Use verified page geometry or keep an existing fixed-layout package. Explain limited reflow and reader controls. |

Never infer permission to restyle from inconsistency. Apply explicit choices within compatibility constraints. Keep the original for comparison. Unsupported combinations return a reason and eligible alternatives.

## Template contract

Each backend/templates/{id}/ module supplies config.json, stylesheet.css and an approved preview.png. The shared lxml renderer escapes content and creates semantic XHTML. Version the module with its sample. Render only supplied matter. Never invent copyright text or duplicate chapter labels.

### Automatic Word structure

Use the same [style resolver](../backend/word_styles.py) for uploaded DOCX and normalized DOC. Keep original text and source style names. Resolve paragraph styles by name, built-in ID and base style. Direct outline levels override inherited levels. Word values 0–8 map to EPUB headings 1–6, with deeper headings kept at 6. Value 9 cancels an inherited outline. Keep saved contents entries out of chapter navigation.

| Word evidence | Treatment |
|---|---|
| Normal, No Spacing, Body Text | Check wording and nearby prose. Spacing alone does not establish a chapter. |
| Title and Subtitle | Use title-page roles. The optional third display line between subtitle and author is a tagline. A Subtitle immediately below a chapter heading on the same page becomes a chapter subtitle in presets. |
| Heading 1 and deeper headings | Start chapters at level 1. Nest lower headings in navigation. |
| Quote and Intense Quote | Keep a quotation even when it reads “Chapter One”. |
| List Paragraph | Read direct and inherited numbering, including cancellation with numId 0. Without numbering keep the paragraph without inventing a marker. |
| Subtle Emphasis, Emphasis, Intense Emphasis, Strong | Read actual run properties and direct overrides. Preserve uses supported source fonts, sizes and colors. Presets retain inline marks. |
| Subtle Reference, Intense Reference, Book Title | Treat these as character styles. A cited title in bold or small caps alone does not establish a heading. |

Two distinct structural styles such as Title and Subtitle provide evidence of partial formatting even without headings. Recognize `Ch. 2 — The crossing` and check for prose following a sentence-case title below a separate chapter number. Keep adjacent bare numbers out of the chapter list. In presets, when no chapters have been found, repeated short, isolated sentence-case lines followed by prose can identify chapter starts. For example, `Under the old bridge` followed by `“Will we get there in time?”` can qualify when the pattern repeats. Keep inferred boundaries reviewable.

Judge formatting by what the author did. Real heading styles make a book formatted, headings shown by bold, size or centering make it partially formatted, and lines that only read like chapter titles leave it raw. Recommend Preserve for consistently styled documents or at least two chapters with explicit page starts. Keep a standalone chapter number and following first-level heading in one spine item when no page boundary or content intervenes. Retain both blocks and link to the number. Presets style the pair separately and discourage breaks between them. Take lines such as 1. The Keeper as chapter titles only when they count up from 1 without gaps, number at least three and each have 60 or more words below, because lists count up too. Add a plain title line below a lone chapter number to its contents entry. Fill a standalone empty Contents page before the chapters with links while retaining populated contents. A name-like centered subtitle on an isolated two-line title page can supply an editable author suggestion. Word template users can review and correct roles from Details. Preserve carries inferred chapter boundaries into the original styling and keeps existing explicit boundaries.

[Review evidence](../backend/word_review.py) assigns qualitative confidence before edits. High covers explicit Word styles, native structures, cached contents and strong text markers. Medium reflects contextual evidence such as boundaries or ordinary prose. Low identifies ambiguous lines and weakly inferred roles. Keep these labels separate from the observed success rates in the [synthetic benchmark](WORD-BENCHMARK.md). Run both locally.

#### Patterns across a manuscript

Resolve [conflicting Word outline levels](../backend/word_priority.py) before the first section split, so Keep, templates and both draft previews agree. A short, isolated opening with a credible byline and a real page boundary before the first chapter can take priority over stray heading levels. Keep title, subtitle and author on their own page. When a colon joins the two title lines, suggest the combined title without replacing supplied metadata.

Successive numbered chapter labels with intervening text can override a lower outline level when both start new pages or one is already top-level. Exclude saved contents and links from this evidence. Preserve genuine subheadings and isolated nested numbers. In a confirmed sequence, treat ordinary sentence paragraphs with accidental outline formatting and runs of heading-styled prose as text. Keep standalone scene markers out of navigation. Nest appendix headings under the appendix without skipping levels. A new top-level page or named back section can end that grouping. See [Word reflow tests](../tests/test_word_reflow.py).

For English manuscripts with three distinct explicit level-one titles sharing a phrase of two to four words, check other standalone titles with that opening. Require title casing, a layout cue, unique wording and at least 40 words of following content. A Word List Paragraph style alone does not prove that a line belongs to a numbered list. Exclude actual list items, linked lines, saved contents and explicit lower headings. Keep a nearby inferred chapter number under its parent when only a short definition intervenes and there is no page boundary or paired title. Keep explicit headings intact after resolving outline conflicts.

Keep My Formatting carries confirmed named front and back headings and the nested chapter level into navigation with the original styles. Omit an unlinked empty opening file left by leading blank paragraphs. Templates retain short copyright continuations and an adjacent ISBN label with the copyright text. In an established chapter sequence, a centered time shift before prose can be a section title without a new chapter.

For Word reflow, allow long strings to wrap and cap oversized display type and large indents on narrow screens. In Keep, center level-one titles padded by eight or more leading spaces using CSS, preserving the underlying text. Collapse extra visual space after two consecutive empty paragraphs while retaining the elements and explicit breaks. Ignore bare automatic note placeholders without text or objects. Keep real notes and their return links. Retain typed numbers independently of Word list markers. These adjustments introduce no author-facing notifications.

Before assigning body roles, [compare eligible lines across the book](../backend/word_patterns.py). Use the dominant font family, half-point size, bold and italic weighted by character count, then compare alignment, space above and below and first-line and left indents. A candidate needs a short plain line followed by prose. Respect existing assignments, nested headings, citations, links and object boundaries. Newly inferred chapters cannot provide evidence for other candidates in the same pass.

* Compare distinctive lines with two matching established chapter starts. Allow one point of size drift or two points of spacing drift in a single property when at least three starts and 75% agree. Without anchors, look for at least three matching display lines distinct from prose. Weaken style-only evidence for spans with fewer than 20 words or a fifth of the typical chapter span.
* Compare saved and typed contents entries with manuscript text and combined heading labels. Remove leaders and page numbers for comparison. Normalize case, Unicode, spaces and dashes. Exclude missing, ambiguous and subordinate TOC 2–9 matches from contents-based promotion. When entries disagree on order, retain only matches shared by every longest increasing subsequence. Flag the discrepancy. Two matching established chapters support an ordered list. For example, between headings “South” and “North”, a unique “High Water .... 4” entry can identify the otherwise plain chapter “high water”.
* For **additional** chapter starts, use the calibrated pattern score. At 95% or above, apply automatically. From 85% to below 95%, apply and flag for review. From 70% to below 85%, offer an unchecked suggestion. Otherwise leave the existing interpretation in place. Sparse patterns abstain. An additional unscored rule applies with review when at least three unique contents matches each introduce two substantial complete paragraphs and there are no independent anchors. Repeated highest-level headings below level one can establish chapters when no other chapter level exists. A single Heading 1 that opens the manuscript becomes the book title when at least three Heading 2 lines follow and only short lines separate it from the first. Chapter labels, parts and named front or back matter never qualify. Never use the final role score to change explicit Word structure or override an author's choice.

Report inconsistencies before user edits. Check repeated or skipped chapter numbers within parts, jumps in heading depth, unusual chapter styles or body indents, consecutive manual page breaks, author lines inside chapters and unusually short chapters. Require a 75% majority over at least four chapter headings or eight body indents. Flag indentation differences from 12 points. Flag a chapter shorter than a fifth of the median when there are at least four and the median is at least 100 words. Warnings never delete breaks, renumber chapters or rewrite paragraphs.

Apply approved substitutions on the presentation copy before rebuilding navigation. Changing one line of a number and title pair must dissolve the old combined label. Recombine compatible adjacent pairs, retain page boundaries, and recompute opening paragraphs following a correction. Keep native lists, tables, linked captions and notes fixed. Confirmed metadata remains independent of classifications. Preserve order, block IDs and every original run. Each export starts from the stored baseline.


Use the manuscript's most common font size weighted by text length, paragraph spacing, blank lines and alignment to interpret short lines. Treat manual breaks, inherited or direct page-break-before settings and new-page sections as boundaries. Coalesce adjacent breaks. Count saved layout wraps separately. Continuous sections and ordinary overflow do not start new chapters. Read section numbering changes as review evidence. Never calculate physical pages through a printer.

Keep recognized standalone title, copyright, dedication and epigraph pages in separate reading-order entries. Apply a preset to the detected roles. Presets also keep an explicit break straight after the title page, including one typed on a blank line. Unheaded text there gets its own reading-order entry titled Front matter, without a contents entry. They leave out other explicit breaks inside a section. Preserve formatting keeps explicit breaks as CSS page breaks inside the original structure. Exclude separate print headers and footers with a warning. Leave out unsupported DOCX margins with the same warning.

Authors can correct chapter starts for every reflowable mode. [apply_outline](../backend/chapters.py) moves section and contents entries on a copy. Text, order and styling stay unchanged. Authors can also rename a chapter. After structure detection, rename_chapters in the same module changes its contents entry and the page metadata derived from it. The heading in the text stays as written.

Run [Word structure detection](../backend/word_structure.py) locally on a copy for analysis and for each Word preset conversion. Preserve formatting skips this pass. Respect explicit styles, nested headings, links, lists, tables, images, notes and verse. Never add missing sections or change manuscript text. Compare ordered block IDs and runs against the untouched source before packaging.

Use metadata, adjacent title and author lines, legal notices, dedication phrases and credited quotations near the opening. Look for numbered markers, title lines, repeated heading patterns, nearby prose, alignment, type size and emphasis. Combine separate number and title lines into one navigation entry while retaining both source blocks. Recognize named introductory and closing sections. English wording rules are heuristic. Inspect the preview before accepting inferred boundaries.

### Word elements

[The Word classifier](../backend/word_elements.py) combines explicit styles, stored objects, nearby text and page boundaries. The [inventory test](../tests/test_word_elements.py) checks 43 categories. Lists and tables have separate output classes within one category.

| Group | Supported elements |
|---|---|
| Front | Half title, book title, subtitle, tagline, author, publisher, copyright, ISBN, dedication, epigraph, existing contents, foreword, preface, introduction and prologue |
| Body | Part number, part title, chapter number, chapter title, chapter subtitle, section heading, subheading, opening paragraph, body paragraph, block quotation, dialogue, scene break, poetry and verse, image caption, lists and tables, footnotes |
| Back | Epilogue, afterword, acknowledgments, about the author, other books, appendix, glossary, references, bibliography, endnotes, index and author contact |

Look for a repeated isolated title before the complete title page, matched number and title pairs, shorter emphasized lines, verse line breaks, inset quotations and adjacent rows. Use native notes, lists and tables when available. A typed approximation receives presentation styling only. Preserve all runs. Recognize cached or typed contents entries and exclude them from generated chapter navigation. Leave printed page numbers intact and warn on imported cached fields.

[Verse detection](../backend/verse.py) serves Word and PDF. It recognizes a poem typed with one line per paragraph from short lines that pause or run on, and from repeated stanzas. It must leave speech, clipped sentences, addresses, titles, contents entries, ingredients and plain lists alone. When unsure, keep the lines as ordinary paragraphs. Template output sets each stanza in one paragraph with a break after every line, except across a page break or a link target. Only in a book made mostly of poems, and without recognized chapters, does a separate title above a poem become a chapter.

For a title page such as *The Quiet Coast / A journey home / Some journeys take a lifetime to finish. / Avery Stone*, retain four separate paragraphs. Center the short introductory line as a tagline below the subtitle. Use the byline alone for the author suggestion. Let text wrap on narrow screens. When two unstyled chapters repeat the same title, subtitle and prose pattern, check that pattern before suggesting an author.

For *The Last Ferry / Before the first light / We left the harbour before the rain arrived.*, style the second line as a chapter subtitle and the third as the opening paragraph. Require supporting evidence such as a Word style, emphasis or a short title-like line followed by prose. A short ordinary sentence can start a chapter. Respect explicit boundaries and nested headings. Keep the tagline and subtitles out of navigation. Apply these presentation roles on the template copy only.

Class names follow the element names, such as book-title, author-name, contents-title and scene-break. [genre.css](../backend/templates/genre.css) supplies a rule for every category.

For DOC, DOCX and EPUB, apply the shared element rules in backend/templates/word.css, then the design's own rules. Keep Preserve and PDF independent of word.css. Font names are preferences with generic fallbacks. Reading systems can override typography.

### Genre designs (version 5)

Thirteen genres hold six designs each, 78 in all. The first 30 replaced Classic, Modern and Elegant on 2026-12-24. Version 2 on 2026-12-26 added 48 in eight genres and gave every design its own front and back matter. The suggested design is Hearth, Side A for books with lists, tables, notes or nested contents, and Saga for books with verse. Each folder holds config.json with its genre, name and description, stylesheet.css, divider.svg and preview.png. [genre.css](../backend/templates/genre.css) covers every element category once. A design's stylesheet follows it and changes only what makes that design distinct. Both apply to Word, EPUB and PDF sources.

They follow interior layout conventions seen in Penguin Random House's public previews on 2026-12-24 and 2026-12-26: heading position, capitals, drop caps, small-cap openings, datelines and rules. Version 4 on 2027-01-01 compared every genre with those previews again, widened the space around chapter titles and gave each design its own copyright page. About 66 of the 78 references had interior pages to view. Into the Blue, Barbarian’s Choice, Fall for a Fairytale, Lovestruck, Warrior of the Shards, Exhumation, Infinite Wisdom, Land, Ruth, The Faraway Inn and Empire did not, so their designs were checked against other books in the genre. Version 5 gave three designs in each genre a different heading structure and replaced the thin text face in Temple and Ascent. Do not copy those books' artwork, title lettering, maps, logos, text or fonts. Version 3 pairs each template with an original monochrome vector divider. The references below concern the original layout choices only. The decorative artwork, alignment and revised typography are Manupub’s own. Each design names bundled [Google Fonts](#google-fonts) first, then web-safe fonts. The EPUB embeds the ones it uses.

| Genre | Design | Look | Layout reference |
|---|---|---|---|
| Romance | Love Letter | Flowing script and a love knot, like a handwritten letter. | The Soul Mate |
| Romance | Postcard | A ruled line and sealed envelope turn the title into an address. Places and dates appear in smaller type when present. | Into the Blue |
| Romance | Rom-Com | A large chapter number stands beside a bold title and two tilted hearts. | Barbarian’s Choice |
| Romance | Starlit | Paired stars shine above playful serif headings. | Just Like a Dream (Dell) |
| Romance | Storybook | A rose on curling stems, small caps and a slim drop cap. | Fall for a Fairytale (Dell) |
| Romance | Sweetheart | A heart between fine strokes and a softly shaded initial. | Lovestruck (Dell) |
| Fantasy | Atlas | A compass rose under framed capitals, like the title on a map. | The Endless War (Del Rey) |
| Fantasy | Court | An engraved crown and lettered capitals with a tall, light initial. | A Glimmer of Death |
| Fantasy | Moonfall | A crescent and widely spaced capitals hang low on the page, like a night sky. | Defy the Dusk (Del Rey) |
| Fantasy | Sun Ring | A solar seal below the title and a ring around a separate chapter number. | Warrior of the Shards (Ace) |
| Fantasy | Thornwood | Thorny leaves separate the chapter number from a bold serif title. | The Last Dragon Queen (Ace) |
| Fantasy | Wingspan | A towering pale numeral rises over the title and a winged jewel. | God of Thieves (Ace) |
| Science Fiction | Airlock | A sealed hatch and cut rails under spaced spacecraft labels. | The Forever Dead (Del Rey) |
| Science Fiction | Dossier | The number and title share one ruled line, like the top of a case file. | Exhumation (Riverhead) |
| Science Fiction | Quadrant | Two rules hold spaced capitals and a four-cornered sight. | Love Galaxy (DAW) |
| Science Fiction | Signal | A waveform, a narrow chapter label and a right-aligned dateline. | Infinite Wisdom (Del Rey) |
| Science Fiction | Star Chart | An orbit beneath broad chart lettering, with a sans-serif opening line. | Songs of the Sun Eater (DAW) |
| Science Fiction | Transmission | A signal bar runs down the left of the heading beside a radio burst. | Detour |
| Mystery and Thriller | Cold Case | A huge gray case number looms above the title and a crosshair. | Revenge Prey |
| Mystery and Thriller | Countdown | Heavy rules close in on the title and a clock. | Big Little Truths |
| Mystery and Thriller | Evidence | A large exhibit number stands beside widely spaced capitals and an evidence tag. | The Amateur (Doubleday) |
| Mystery and Thriller | Stakeout | A right-aligned sight line and a sans-serif entrance to each scene. | Exit Strategy |
| Mystery and Thriller | Undertow | A broken current beneath heavy condensed titles, with a tall grey initial. | Getting Away with Murder |
| Mystery and Thriller | Verdict | Balanced scales, formal small capitals and a shaded drop cap. | The French Illusion (Doubleday) |
| Gothic and Horror | Blackwood | Carved capitals, a dagger between thorns and a shadowed initial. | The Only One Left |
| Gothic and Horror | Coven | A watchful eye looks out above heavy, curved lettering. | Witchcraft for Wayward Girls (Berkley) |
| Gothic and Horror | Nightlight | An eclipse beneath stark left-aligned headings, with a quiet opening. | The Final Girl Support Group (Berkley) |
| Gothic and Horror | Outbreak | A thick warning bar and a broken pulse line mark each heading like an incident report. | World War Z |
| Gothic and Horror | Reliquary | A pointed gothic window, high capitals and a small-cap opening line. | Innamorata (Del Rey) |
| Gothic and Horror | Vacancy | A motel keyhole and lonely title sit low on an empty page. | How to Sell a Haunted House (Berkley) |
| General and Literary Fiction | Expedition | Small capitals and a north star sit low on the page above a pale opening letter. | The Last of Earth |
| General and Literary Fiction | Hearth | Spaced serif capitals, a small diamond and a large pale initial. | The Keeper |
| General and Literary Fiction | Margin | A fine line runs down the right edge beside a quiet heading. | Switzy |
| General and Literary Fiction | Orchard | A leaf on a thin line rests above delicate capitals. | Under Story |
| General and Literary Fiction | Saga | A printer’s flower under stately capitals for family chronicles. | The Pirate Queen (Doubleday), front matter only |
| General and Literary Fiction | Side A | A left-aligned number and title, two strokes and an italic opening line. | Exit Party |
| Historical Fiction | Corsair | A mariner’s star under engraved capitals, with small sans-serif labels. | The Pirate Queen |
| Historical Fiction | Homestead | A sheaf of wheat, airy capitals and a double frame on the title page. | Land |
| Historical Fiction | Jazz Age | A big slanted number leads a bold title and a geometric fan. | Cool Machine (Doubleday) |
| Historical Fiction | Manor | Double rules frame formal serif capitals and an estate seal. | Ruth (Modern Library) |
| Historical Fiction | Riverboat | A double rule tops tall, left-aligned poster lettering and a paddle wheel. | James (Vintage) |
| Historical Fiction | Temple | A laurel sprig pairs with letters that look carved in stone. | I, Medusa (Random House) |
| Young Adult | Briar | A blossom between thorns, plain capitals and a tall drop cap. | The Faraway Inn (Delacorte) |
| Young Adult | Drift | Rounded, left-aligned headings and a paper plane float low on the page. | The Pools (Delacorte) |
| Young Adult | Ember | A small flame under flared capitals, for epic adventures. | Empire (Putnam) |
| Young Adult | Nightbloom | A giant pale numeral glows above tall, narrow letters and a moonflower. | The House of Gardenias (Dutton) |
| Young Adult | Orbit | Bold rules band each title and satellite. Narrator names stand out when used as titles. | Blightfall (Delacorte) |
| Young Adult | Shoreline | An evening wave, soft left-aligned headings and sans-serif openings. | We Fell Apart (Delacorte) |
| Children’s Fiction | Campfire | A big, friendly number sits above rounded capitals and a small campfire. | When Tomorrow Burns (Random House) |
| Children’s Fiction | Castle | A turret under bold storybook capitals, with a sturdy initial. | The Poisoned King |
| Children’s Fiction | Field Notes | The number and narrow title share a ruled line, like a page in a field journal. | The Library of Unruly Treasures (Yearling) |
| Children’s Fiction | Lantern | A lantern beneath small capitals, with a slim drop cap. | The Neverfear (Knopf) |
| Children’s Fiction | Looking Glass | A looking glass, a playful chapter number and a bold title. | Alice with a Why |
| Children’s Fiction | Stardust | Stars scatter above brush-lettered chapter titles. | When You Trap a Tiger (Yearling) |
| Biography and Memoir | Daybook | An open diary sits above widely spaced letters. | My Book of Days |
| Biography and Memoir | Front Porch | A window motif, a warm framed book title and small spaced labels. | Through Mom's Eyes (Putnam) |
| Biography and Memoir | Ridgeline | A mountain outline beneath italic headings, with a grey initial. | All That's Unseen |
| Biography and Memoir | Sketchbook | A large number stands beside narrow capitals and a pencil stroke. | Work in Progress |
| Biography and Memoir | Soapbox | Oversized titles stand alone, with no ornament to soften them. | Ten Lives (Random House) |
| Biography and Memoir | Trailhead | A trail marker beneath sturdy capitals, with small-cap openings. | American Rambler (Knopf) |
| History and Politics | Archive | A small folio, centred capitals and calm serif text for long histories. | The Cauldron (Knopf) |
| History and Politics | Dispatch | A heavy rule tops bold capitals and a star. Places and dates appear in bold when present. | Tidal Wave (Ballantine) |
| History and Politics | Docket | The number and a narrow, bold title share a double-ruled line, like a court filing. | Department of Fate (Crown) |
| History and Politics | Ledger | Ruled columns, high-contrast lettering and a framed book title. | A Fabulous Debt |
| History and Politics | Reckoning | A thick vertical bar backs left-aligned poster lettering. | America, U.S.A. (Crown) |
| History and Politics | Testimony | A small seal beneath formal small caps and a light drop cap. | They Stole a City (Penguin Press) |
| Self-Help and Business | Ascent | Rising steps and generous space separate strong capitals from the text. | The Law of the Sublime (Viking) |
| Self-Help and Business | Blueprint | A large step number stands beside a bold, narrow heading and a grid. | Little Bosses Everywhere (Crown) |
| Self-Help and Business | Bright Side | A sunrise beneath light sans-serif capitals. | Joyful, Anyway (Dial) |
| Self-Help and Business | Compass | A compass needle under a gentle serif title and a small spaced label. | Why Am I Like This? |
| Self-Help and Business | Dialogue | A very large gray number introduces a compact title and opposing arrows. | How to Disagree Better |
| Self-Help and Business | Keystone | Two fine rules support a simple heading and a keystone. | The Meaning of Your Life (Portfolio) |
| Poetry | Cabaret | A stage light, bold condensed titles and centred performance verse. | Eat the World (Penguin Books) |
| Poetry | Hush | Short, left-aligned titles sit low on the page with a small pause mark. | Time Is a Mother (Penguin Books) |
| Poetry | Manifest | A fine rule and a ripple bracket the uppercase title above left-aligned verse. | Call Us What We Carry (Viking) |
| Poetry | Meadow | A grass stem beneath airy titles, with a gentle verse inset. | Dog Songs (Penguin Books) |
| Poetry | Tender | A petal beneath high-contrast capitals, with soft italic subtitles. | Remember Love |
| Poetry | Wayfarer | The number leads the title on one line, with a path arrow beneath. | Instructions for Traveling West (Dial) |

#### Chapter dividers

Place one decorative divider beneath the heading, before any subtitle, unless the design’s [chapter opening](#chapter-openings) moves or omits it. Title and contents pages always keep it. Align it to the heading and keep it on the same page. The mark must survive both a single heading and a separate chapter number plus title. Avoid invented dates, speaker names and chapter labels. Keep the shape visible in grey, with no dependence on a particular font. Use compact rules and marks for poetry and literary fiction. Leave verses, author-supplied scene markers and reading order intact. For horror, science fiction and thrillers, differentiate scene transitions with spacing, short rules beside the existing marker and, where appropriate, a change to the first line.

Use a CSS background on an empty pseudo-element. Package the selected design’s local divider.svg once as an image/svg+xml resource. For generated previews embed the same bytes as a data URL. Never read divider artwork from the manuscript. Keep it out of navigation, sample text and the author’s image count. Keep My Formatting adds no Manupub ornament. A reader that suppresses backgrounds still shows the complete text. Reduce tracking and title size on narrow screens.

#### Pages around the chapters

Use the same divider on the title, contents, parts and chapters. The half title echoes the lettering without the divider.

| Page | Treatment |
|---|---|
| Title page | Title largest, then the motif, a small subtitle, the author at about half the title size and a small publisher line. The half title repeats the title smaller. |
| Copyright | Small type in a narrow column, different in every design. See [copyright pages](#copyright-pages). |
| Dedication | No heading. Small text about a third of the way down, in italic, roman or small capitals as the design asks. |
| Epigraph | Inset left. The last of several lines is the credit, set smaller and to the right. |
| Contents and parts | The title's typeface and motif at a smaller size, with a spaced part label. |
| Prologue, epilogue and other matter | The same heading, drop cap or small-cap opening as a chapter. |
| Scene break | Preserve the author’s marker. Recognize a lone # on its own line in Word and PDF, but not in a table cell or list item. Use the design’s spacing and opening-line treatment. |

#### Chapter openings

Three designs in each genre change the structure of the heading, never the same way twice within a genre. The other three keep the number, title and divider stacked.

| Opening | Treatment | Designs |
|---|---|---|
| Beside | The number stands to the left of the title. It moves above the title on a phone when it is large. | Rom-Com, Evidence, Jazz Age, Sketchbook, Blueprint, Wayfarer |
| Tall numeral | A large grey number above a smaller title. | Wingspan, Cold Case, Nightbloom, Campfire, Dialogue |
| Motif first | The divider sits above the title, after any number. | Starlit, Thornwood, Coven, Orchard, Stardust, Daybook |
| Band | Rules above and below the title and divider. | Quadrant, Countdown, Manor, Orbit, Keystone |
| Top rule | A full-width rule between the number and the title. | Postcard, Riverboat, Dispatch, Manifest |
| Shared line | Number left and title right over one full-width rule, without the divider. | Dossier, Field Notes, Docket |
| Bar | A heavy vertical bar beside the whole heading. | Transmission, Outbreak, Reckoning |
| Edge | A hairline down the right of the heading, without the divider. | Margin |
| Low | The heading starts lower on the page, and less so on a phone. | Moonfall, Vacancy, Expedition, Drift, Hush |
| Plain | An oversized title without the divider. | Soapbox |

Set only figures or a short Roman numeral large or beside the title. The engine marks those with the numeral class. A worded label such as “Chapter Twelve” keeps the label size above the title. A chapter without a number keeps the rest of the structure. Reading order never changes.

#### Title spacing

Chapter text starts at least three ems below the title and divider, and most designs leave four to five. In the printed previews the pause is three to eight lines, shortest in poetry. Apply the same pause when a chapter opens with a quotation, verse, list or table. A subtitle sits close to the title and takes the pause below itself. Titles use a line height of at least 1.15 and balanced lines. A chapter number stays at least .4em clear of its title.

On narrow screens reduce long titles so a word is not split, and align text left to avoid wide gaps between words.

#### Copyright pages

Each design sets its own alignment, depth, measure, size, leading and first line, plus a rule, frame or divider where it suits the genre. No two share a layout. Keep the wording and order of the notices. A publisher line among them reads as one of the notices. Widen the column on narrow screens.

The previews hold opening pages only. Epilogue and back matter styles are inferred from how the same books set introductions and chapters.

Drop caps use ::first-letter and small-cap openings use ::first-line, so no word is split in the reading order. A reader that ignores either shows a plain opening. Avoid black, white and negative margins. Hardware readers have not been checked.

### Unformatted manuscripts

For DOC and DOCX, clean_typing in [word structure](../backend/word_structure.py) works on a copy before a design is applied. It removes blank paragraphs and the tabs or spaces typed before a line. Judge spacing chapter by chapter when a chapter has at least four gaps, and by the whole book otherwise, so a chapter typed with blank lines looks like the others. When most paragraphs are separated by blank lines, a longer gap marks a pause and one blank line stays. When few are, each blank line stays. Verse, lists, tables and contents entries keep their spacing. A date, time or dated place directly under a chapter title becomes the chapter subtitle. Quoted speech that opens a chapter or scene takes the opening style. Preserve formatting skips all of this.

### Added pages and corrected details

[Added pages](../backend/pages.py) require an explicit choice and a template. Add only missing pages. For a recognized existing plain-text page, replace its body in place only when explicitly selected and changed. Keep the section, heading and first target ID. Preserve unchanged runs and restore the original when disabled. Exclude ambiguous matches and complex pages with linked content or non-text blocks from replacement. After the cover, place title, copyright, dedication and preface in that order. Append acknowledgements and then the author biography after the manuscript. Keep additions out of chapter navigation. The optional title page uses the title, author and publisher. For the other five sections, render each nonempty line as a paragraph. Keep inline marks and safe links, including edits that change only formatting. Group consecutive bullets or numbers into lists. Render quotes as blockquotes and user dividers as horizontal rules. Apply explicit alignment to the selected paragraphs. Treat markup typed by the user as literal text. Give the preface, acknowledgements and biography their own headings. An older request for copyright without custom text retains the generated notice.

Book Details sets EPUB package metadata. Preserve the manuscript’s title, half-title, byline and other printed text, including their original runs. Only a new page the visitor explicitly adds may use these fields as visible text.

### Paragraph rules

Use flush opening paragraphs after headings and scene breaks. Keep original scene markers. Map explicit Word paragraph styles such as Title, Subtitle, Author, Copyright, Dedication, Chapter Subtitle and Section Title to presentation classes. Existing Heading 1 chapter boundaries remain separate spine documents. When changing the presets, regenerate each preview.png and run `python -m examples.template_samples` to refresh the sample pages and the catalog the Format step lists. Those pages come from the same extraction, structure and packaging code as a conversion.

Use relative units in reflow. Keep heading ranks, emphasis, links, superscripts, footnote returns, table structure, image-caption associations, scene breaks and intentional poetry whitespace. Suppress automatic prose indentation in verse. In Preserve, take spacing that a Word paragraph and its style leave open from the document defaults, leave out the space Word leaves out between paragraphs of one style, and scale lengths to the text size they apply to. Keep a heading that is not bold in Word light. Choose the generic fallback family by the kind of font. Keep the displayed width, side and crop of a picture, and add no borders to a table that has none. Never apply drop caps where they split a word in the reading order. Use approved fallback families if a font is unavailable or embedding rights are unclear. Report substitutions.

Map intentional paragraph spacing, alignment, indentation and line height separately from inline styles. Preserve left and right insets, text color, all caps and fixed line spacing. Use left alignment instead of justification on narrow screens. Remove print furniture only after confirming it is outside the manuscript flow. Flag uncertain cases. Page numbers, exact line wraps and absolute positioning cannot be promised in reflow. Changing templates must regenerate from the same baseline without stacking CSS or rerunning analysis.

## Print PDF openings

Recognize separate title and byline pages, dedications, attributed epigraphs, printed contents, parts, chapters and named front and back matter from local evidence. A chapter number and a nearby left-aligned title can also form one heading. Reuse the shared manuscript rules for body elements, contents matching, typography and chapter anomalies. Keep uncertain starts as paragraphs with review suggestions. Apply the selected design to recognized roles. Preserve uses the PDF source styles. Both modes use the same author-approved chapter boundaries.

Promote an isolated printed number when it fills exactly one gap between two explicit chapter openings. For example, “Chapter 1”, “Two”, “Chapter 3” can form three chapters. Keep the original labels. A complete printed contents list of at least two unique entries can confirm matching candidate page openings in the same order. Leave incomplete matches optional. Never supply missing text, renumber headings or require a chapter correction to finish conversion.

Group an isolated centered part or chapter label with its display title for navigation. Render the label on its own line in the same heading. Keep title-page text centered and avoid template indents in publication details. Preserve mode uses inferred spacing and available fallback fonts. See [output audit](OUTPUT-AUDIT.md).

For PDF reflow, reuse named styles by role, font family and relative size. Keep IDs for navigation and linked targets. Infer prose leading from repeated line spacing when enough samples exist. Allow unbroken text to wrap on small screens. Preserve retains scalable text and uses available reader fonts. Center each recovered page image between page breaks and constrain its height and width to the viewport. Fixed layout keeps page geometry, print line endings and positioned artwork. Search depends on available native page text.

### Preserve typography for print prose

Use the repeated prose measure and line spacing to infer a relative body size and leading. Keep the common spaced style flush with a 1.167em gap. Use compact spacing before closely following text and closing ornaments. A clearly inset first line with a return to the left margin supports a 1.5em indent. These are house style choices calibrated against two edited books. Readers can substitute fonts and adjust sizes.

Keep chapter numbers and titles in one heading with separate visual lines. Give illustrated openings, part headings and title pages their own spacing. Reduce large opening offsets on short viewports. Reflow same-font subtitle lines together above the byline. Refer to locally available font families and generic fallbacks. Do not extract or bundle fonts from editorial references.

### Embedded fonts in PDF Preserve

Inspect native PDF font resources with FontTools. Select by family, weight and slant using the text actually styled in each face. Check transformed case on part headings and subtitles. Treat labels and titles separately. Use one complete subset per face. Never join unrelated subsets by name alone. Keep reader fallbacks for missing glyphs, unsupported encodings, ambiguous permissions or damaged fonts.

Accept editable or installable embedding flags (8 or 0). Keep the original permission bits. For TrueType, omit mappings to empty outlines. For supported name-keyed Type 1C subsets, retain the original CFF program inside an OpenType wrapper with inferred metrics and a Unicode map. CID-only CFF reconstruction and recovery of missing kerning or shaping tables remain unsupported. A passing flag check cannot establish the publisher's full rights.

Write only accepted faces into the Preserve EPUB, with local CSS font rules and manifest entries. Verify the font inventory and bytes when reopening the package. Report each decision in fontFaces and retain fontFallbacks for families with unavailable faces. The sandboxed web preview uses local fallback fonts. Inspect the EPUB in a reading system with publisher fonts enabled.

### Google Fonts

Every design uses the closest open match to the commercial font it was first drawn with. Embed the families the book's own rules name, and no others.

| First drawn with | Google Font |
|---|---|
| Iowan Old Style, Palatino | Literata |
| Garamond | EB Garamond |
| Baskerville | Libre Baskerville |
| Georgia | Gelasio |
| Didot | Playfair Display |
| Copperplate | Cinzel |
| Snell Roundhand | Pinyon Script |
| Gill Sans | Cabin |
| Futura | Jost |
| Avenir Next Condensed | Roboto Condensed |

Visitors can replace these fonts. Offer one choice each for book title, subtitle, author name, headings and body text. A choice left at Template font keeps the design's own font. Headings cover chapter and part labels and titles, chapter subtitles, section headings, drop caps and headings such as dedication and prologue. Body text covers everything else, including the dedication itself, quotations and opening lines. Divider images remain independent of font choices.

[The catalog](../backend/fonts/catalog.json) lists 48 families, 12 each for serif, sans serif, display and script. The 24 serif and sans serif families have regular, bold, italic and bold italic files and are available for body text. All use the SIL Open Font License, which is stored beside each family. Embed every file of each family unchanged, so readers never need a network connection. Characters a font lacks fall back to a web-safe font. Conversion checks each file against its SHA-256 digest and never downloads. To change the list, edit and run [update_fonts.py](../tools/update_fonts.py). Preserve and fixed layout refuse font choices.

## Generated files

Reflowable books carry the contents list twice: the EPUB 3 navigation page and toc.ncx for older readers. Hidden landmarks point to the cover page and the first chapter. They never point to the navigation page, because it is outside the reading order and EPUBCheck rejects that.

The [markup plan](../backend/markup.py) names everything once. The writer and the checker both use it.

| Part | Rule |
|---|---|
| Section files | Name each after its content: title-page, dedication, chapter-1, epilogue. Use the printed chapter number when most chapters have one and none repeats, otherwise count. An unnumbered chapter beside numbered ones becomes section. |
| Other files | style.css, images/cover.png, images/image-1.png and fonts/name.otf. Fixed layout uses page-1.xhtml and images/page-1.png. |
| IDs | Write one only where a link or caption points, as note-1, noteref-1, heading-1, target-1 or caption-1. A link to the start of a section names the file alone. |
| Classes | Write a class only when the stylesheet has a rule for it. The return arrow keeps its class for readers and tests. Word Preserve classes come from the source style name, with -v2 and so on for variants. |
| Text | Join neighboring runs that look the same. Move formatting shared by a whole Word paragraph onto the paragraph. Keep spaces at the edge of bold or italic text outside its tags. Do not bold a Word heading twice. |
| Layout | Start with an XML declaration and, in XHTML, a DOCTYPE. Indent containers. Never add whitespace inside paragraphs, headings or other text, because it would show. |
| Stylesheet | [Remove rules](../backend/stylesheet.py) for classes the book lacks, join repeated selectors only when no rule between them could decide the same property, and print one declaration per line. |

Each change must leave the words, marks and appearance as they were. The one intended difference is that Word headings made bold in the source no longer use the heaviest face of the font.

## Repeated openings and broken lines

When no other rule finds a chapter, at least three short lines before prose can start chapters with review: dates and times, names that return as narrators, or lowercase lines set apart by space. Names need two different narrators and four openings. Ordinary short prose never qualifies.

In presets, rejoin prose whose lines were broken by hand, as in text pasted from a PDF. Require at least eight breaks that stop mid-sentence at full width before a lowercase start, and at least 40% of neighboring paragraphs. Add one space, keep every character including a hyphen at the end of a line, and warn.

In presets, three or more consecutive rows with the same number of tabbed columns become a table of the same words, with a warning. Rows of two columns qualify only as short names or figures. A typed [n] links to the one typed note with that number. Keep My Formatting leaves both as typed.
