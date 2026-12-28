# Design system

BookHiiv builds on Geist, the design system of Vercel, and adds one idea of its own: real book pages on a shared neutral backdrop. This file owns color, type, shape, elevation, motion and the look of each control. The [UI contract](UI-UX-SPEC.md) owns what each screen contains. The values were read on 2026-12-25 from the rendered pages of [Geist](https://vercel.com/geist/introduction) and [vercel.com](https://vercel.com/), not from a published token file, so recheck them there before a large redesign.

Use the styling, never the marks. The Vercel name, triangle and logotype are trademarks, and [their guidelines](https://vercel.com/geist/brands) forbid uses that suggest sponsorship or confuse the two brands. Nothing in BookHiiv may imply a connection.

## Principles

1. The book is the picture. Show a real page in a real design, never an illustration of one.
2. Black, white and gray do the work. The backdrop marks book pages, and every other color carries meaning.
3. Edges are hairlines. Shadows are barely visible and only lift what floats.
4. Size makes the hierarchy, not color.
5. One filled black action per screen. Everything else is white or plain. The long landing page repeats its one action at the end.
6. Use the lowest elevation that still reads.

## Color

### How the ten steps work

Every Geist scale uses the same steps, so a step number says what a color is for.

| Step | Use |
|---|---|
| Background 100 | Pages and surfaces. The default. |
| Background 200 | A quiet second background. BookHiiv uses it for the page. |
| 100, 200, 300 | Fill of a component: default, hover, active |
| 400, 500, 600 | Border: default, hover, active |
| 700, 800 | Strong fill, and its hover |
| 900 | Secondary text and icons |
| 1000 | Primary text and icons |

Use solid gray for borders and text. Use translucent gray only in shadows and overlays, where the background should show through. Draw each border once, because overlapping translucent lines darken where they cross.

### Light scales

These are the sRGB values of the Geist documentation. The marketing site serves slightly more saturated ones on wide-gamut screens.

| Scale | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 | 1000 |
|---|---|---|---|---|---|---|---|---|---|---|
| Gray | #f2f2f2 | #ebebeb | #e6e6e6 | #ebebeb | #c9c9c9 | #a8a8a8 | #8f8f8f | #7d7d7d | #4d4d4d | #171717 |
| Blue | #f0f7ff | #ebf5ff | #e0f0ff | #cce6ff | #99ceff | #52aeff | #0072f5 | #0062d1 | #0068d6 | #00254c |
| Red | #fff0f0 | #ffebeb | #ffe5e5 | #fdd8d8 | #f8b9b9 | #f87275 | #e5484d | #da2f35 | #cb2a2f | #391417 |
| Amber | #fff6e5 | #fff4d6 | #fef0cd | #ffdd8f | #ffc96b | #f5b047 | #ffb224 | #ff990a | #a35200 | #4e2009 |
| Green | #effbef | #ebfaeb | #daf6da | #c6f1c7 | #99e69e | #6cda75 | #45a557 | #398e4a | #297a3a | #1b311e |

Backgrounds are #ffffff (100) and #fafafa (200). Translucent black at steps 100 to 1000 is 5, 8, 10, 8, 21, 34, 44, 51, 70 and 91%.

### Dark scales

For reference only. BookHiiv has a light theme and ships no dark values.

| Scale | 100 | 200 | 300 | 400 | 500 | 600 | 700 | 800 | 900 | 1000 |
|---|---|---|---|---|---|---|---|---|---|---|
| Gray | #1a1a1a | #1f1f1f | #292929 | #2e2e2e | #454545 | #878787 | #8f8f8f | #7d7d7d | #a1a1a1 | #ededed |
| Blue | #0f1c2e | #10233d | #0f2f57 | #0d3868 | #0a4380 | #0090ff | #0072f5 | #0062d1 | #52a8ff | #ebf6ff |
| Red | #2a1314 | #3c1618 | #561a1e | #671e21 | #832126 | #e5484d | #e5484d | #d93036 | #ff6166 | #feecee |
| Amber | #291800 | #331b00 | #4d2a00 | #573300 | #6b4105 | #e79d13 | #ffb224 | #ff990a | #f2a20d | #fef3dc |
| Green | #0b2212 | #0f2e18 | #12361b | #0c451b | #126426 | #1a9338 | #45a557 | #398e4a | #62c073 | #e5fbea |

Dark backgrounds are #0a0a0a (100) and #000000 (200). Geist also has teal, purple and pink. BookHiiv has no use for them.

### Roles

Components use these [theme variables](../apps/web/app/style.css), never a step or a hex value.

| Role | Step | Use | Contrast |
|---|---|---|---|
| background, card | Background 100 | Sections, fields, dialogs | |
| muted | Background 200 | The page, dialog footers | |
| foreground | Gray 1000 | Text, icons that lead | 17.9 |
| muted-foreground | Gray 900 | Descriptions, quiet icons | 8.1 on the page |
| primary, primary-hover | Gray 1000, #383838 | The one main action, finished steps | 17.9 with white |
| accent, accent-active | Gray 100, 200 | Fill under the pointer, then pressed | |
| border, border-hover | Gray 400, 500 | Hairlines and fields | 1.2, see below |
| input | Gray 700 | Edge of checkboxes, radio buttons and drop areas | 3.2 |
| disabled, disabled-foreground | Gray 100, 700 | Controls that cannot be used, placeholders | 2.9, exempt |
| selected, -border, -foreground | Gray 100, 1000, 1000 | The chosen option, a file held over the drop zone | 16.0 for text |
| ring | Gray 900 | Keyboard focus | 8.1 on the page |
| ordinal | Gray 700 | Decorative numbers beside steps, hidden from screen readers | 3.1, exempt |
| destructive | Red 900 | Error text and edges | 5.4 |
| destructive-soft, -border, -halo | Red 100, 400, 300 | Error message, ring around a wrong field | 4.9 for text |
| stage | #f6f7f8 | Sample, process and live reader backdrop | Dark text |
| warning | Amber 900 | Advice that does not block | 5.6 |
| success | Green 900 | Finished stages, the ready mark | 5.1 on the page |

The hairline around text boxes follows Geist and is lighter than the 3 to 1 that WCAG 1.4.11 asks for when an edge is the only sign of a control. Every field therefore keeps a visible label and a clear focus state. To meet it by the edge alone, set the field border to Gray 700.

## Type

Geist Sans sets interface text. Geist Mono sets the reader position and zoom percentage. It is a variable font (SIL OFL 1.1) that the build serves from the geist package. Never load it from another host. Book pages are the only other type on screen, always in the fonts of their own design. That contrast is deliberate, so never set interface text in a book font. Numbers that change use tabular figures.

Size, line height, tracking and weight belong together. Use the class, not the parts. Classes marked with a star exist in style.css.

| Style | Size / line | Tracking | Weight | Use |
|---|---|---|---|---|
| display-56 * | 56 / 60 | -0.04 | 600 | Hero title from 1,024 pixels |
| display-40 * | 40 / 44 | -0.035 | 600 | Hero title below that |
| heading-32 * | 32 / 38 | -0.03 | 600 | Step and landing section titles |
| heading-28 * | 28 / 34 | -0.028 | 600 | The same titles on phones |
| heading-20 * | 20 / 28 | -0.018 | 600 | Drop zone, landing step and dialog titles |
| heading-16 * | 16 / 24 | -0.011 | 600 | Section titles |
| copy-18 * | 18 / 28 | -0.006 | 400 | Hero lead, feature statements, questions |
| text-base font-medium | 16 / 24 | 0 | 500 | Landing feature headings with 18 pixel icons |
| text-base | 16 / 24 | 0 | 400 | Reading text: leads, stages, features, answers |
| text-sm | 14 / 20 | 0 | 400 | Help, facts, step names and compact controls. The smallest size. |
| Button | 16, 14 | 0 | 500 | Buttons only |

Tracking is in ems and tightens as the size grows. Every title is semibold. Geist sets marketing titles in regular weight at -0.06 em, which read as thin and cramped here. Headings balance their lines and paragraphs avoid a lone last word.

## Space, size and shape

| Token | Values |
|---|---|
| Space | 4, 8, 12, 16, 24, 32, 40, 64, 96, 128 pixels, all multiples of 4 |
| Gaps | 8 inside a control, 12 between related controls, 16 to 24 between cards, 32 to 40 between groups |
| Control height | 32 small, 36 icon, 40 default, 48 for the landing action. At least 44 on touch screens. |
| Radius | 4 checkbox, 6 fields, 8 default buttons and info cards, 12 messages, full for the landing action, none for the frame, its cells and dialogs |
| Content width | 1,080. Geist uses 1,200 for pages and 1,400 for marketing. |

## Elevation

Geist calls these materials. Each includes its own hairline, so never add a border to one, and never stack two on one element.

| Class | Shadow | Radius | Use |
|---|---|---|---|
| shadow-base | 1px ring at 8% | 6 | Spare. The frame replaced it. |
| shadow-small | Ring, 0 2 2 at 4% | 6 | The chosen sample design |
| shadow-paper | Black ring at 8%, 0 3 5 at 4%, 0 12 26 -8 at 12% | 2 | Sample, process and live reader paper |
| shadow-menu | Ring, 0 1 1 at 2%, 0 4 8 -4 at 4%, 0 16 24 -8 at 6% | 12 | Messages |
| shadow-modal | Ring, 0 32 72 -12 at 6%, 0 8 32 -12 at 8%, 0 8 24 -12 at 12% | 12 | Dialogs |
| shadow-field | 3px ring at 16% | 6 | A field in use |

The page behind a dialog fades to Gray 100 at 80%. It is not darkened.

## Motion

Colors change over 150 ms with cubic-bezier(0.4, 0, 0.2, 1). Dialogs open over 200 ms with the swift curve, cubic-bezier(0.175, 0.885, 0.32, 1.1). The lines of a plain page dim one after another while the file is read. The landing logo and author reviews have their own motion rules below. Honor reduced motion for other effects.

## Components

| Component | Look |
|---|---|
| Button | Primary is black, secondary is white with a hairline, plain has no edge until hover. Medium weight, title case, icon 16 pixels. Disabled turns gray and never fades. |
| Landing action | The pill, 48 high. Download EPUB uses it too. Every other button inside the steps keeps a radius of 8 or 6. |
| Text box, list | White, hairline, 14 pixels (16 on phones). The border darkens on hover. In use it has a thin Gray 1000 border, a Gray 100 fill and no halo. The page editor fills only its text area. When wrong the border turns red with a soft 3 pixel halo and the reason appears below. |
| Dropdown options | Use a white menu, a light gray selected row with a black check and a darker gray highlight for navigation. Keep the system picker where the browser cannot style it. |
| Page editor | Use small icon buttons. Active tools and Apply Link use primary black. Other tools use the plain button style. Link Address uses the standard text field. |
| Font menu | Pin the current category to the top of the menu. Use uppercase 14 pixel semibold text with 0.08em tracking on the secondary background. Indent family names 16 pixels beyond the label and show them in their own typefaces at 18 pixels. |
| Checkbox, radio button | 16 pixels with a Gray 700 edge. Checked is black, including inside a choice cell. |
| Switch | 36 by 20 pixels with a 16 pixel white thumb. Use input gray when off and primary black when on. Align it to the right in a row at least 44 pixels high. Only the switch itself responds to clicks. Associate the text using aria-labelledby. |
| Choice cell | Choices are joined cells as wide as their panel, one per row or two across. The chosen one is white with a 2 pixel black line on its left edge. A tag at the end states its main effect. A description shows only on the chosen cell. A disabled cell is gray and says why. |
| Tag | A Gray 200 pill in 14 pixel text, for a fact of one to four words. Never for a warning or an error. |
| Tooltip | A black label with 14 pixel white text that names an icon button on hover or keyboard focus. Set `title` on the shared Button. Never show the browser’s own. |
| Info button | A 16 pixel icon in a small plain button beside a title or action, at most one each. It opens a small white card on click, because phones have no hover. For background help only. A tag can open the same card, as on suggested chapters. |
| Notes | Minor advice folded into one row with its count, using the accordion. Closed at first. |
| Change row | A full-width row with an icon, a name, an optional tag and an arrow, on the Download step. |
| Section | heading-20 above its controls, 32 pixels below a hairline that runs the full width of its cell. No box and no icon. Lists, switches and choices are rows between full-width hairlines. |
| Drop zone | White with a dashed Gray 700 edge and the format icons. Turns light gray with a black edge while a file is held over it. |
| Book page | A 3:4 white sheet with 2 pixel corners on the backdrop. It shows a sample chapter, or the visitor's title page in the chosen design. Before a design is known, or without a template, it is a plain page. |
| Process panel | Two cells of the frame. The book page takes two fifths on the backdrop, the work three fifths. On phones the page sits above, small. From 768 pixels it is as high as the window allows, between 560 and 960 pixels, like the two-column panel. |
| Two-column panel | Cells of the frame. Controls and a 64 pixel row of buttons take 11 parts on the left, the preview on the backdrop 10 parts on the right. |
| Preview controls | Center a white floating toolbar with 12 pixel corners and shadow-small in the 64 pixel row below the book on #f6f7f8. Group navigation, zoom and display controls with short vertical dividers. Center the chapter selector above the sheet, up to 350 pixels wide with 8 pixel corners and a 40 pixel minimum height (44 on touch). |
| Steps | The first row of the frame, with five joined cells 56 pixels high. Each has its number in the ordinal color, from 768 pixels, and its name. The current one is white with medium weight text and a 2 pixel black line along the bottom. Finished ones have a tick on the right. Phones show five thin bars with the current name and position. |
| Stages | Rows of 16 pixel text between full-width hairlines. A gray spoke spinner on the current stage, green ticks for finished ones, small gray dots for the rest. |
| Facts | Joined cells with what was counted, on Format and Download. A quiet 14 pixel label above a heading-20 value. Empty counts are left out. |
| Progress | 10 pixels high, black on Gray 200, with the percentage beside it |
| Message | White floating card with a red or green icon. The card itself stays white. |
| Dialog | A square white sheet. Two joined 56 pixel cells end it, with the white safe choice on the left and the black confirmation on the right, including for deletion. |
| Note | Hairline box in 14 pixel text. Red text on Red 100 for errors. |
| Frame | One square hairline box as wide as the content, around the landing page and every step. Sections are cells that share their lines, with no gaps, shadows or rounded corners. On the landing page, from 768 pixels, the thirds line up between sections, and a section title takes the first third. On phones the cells stack. A 21 pixel cross in the hover border color marks the top left and bottom right corners. In the hero the backdrop fills its cell to the edges. |
| BookHiiv logo | Use the local [GrailHiiv mark](../apps/web/public/bookhiiv.svg) at 32 × 34 pixels, swinging from −75 degrees to upright (−30 degrees) and back with a three-second ease-in-out in each direction. Set BookHiiv in uppercase Geist Sans Medium at 20 pixels, 4 pixels from the mark. The 62 pixel header has a full-width bottom hairline and up to 1,400 pixels of inner width. Leave 45 pixels above the desktop landing frame and 24 on phones. |
| Site footer | The same on the landing page, blog and written pages. Use a full-width top hairline. Align the links and bottom row to the 1,400 pixel header content. Set 14 pixel medium headings over regular muted links in four columns, two below 768 pixels. |
| Article | One column up to 46 rem wide, centered in its frame cell. Title in display-40, text in copy-18 and headings in heading-28, 20 and 16. Links are underlined. Wide tables and code scroll by themselves. |
| Publishing logos | Four plain monochrome logos in a single row, two per row below 768 pixels. Omit headings, links and hover treatments. |
| Author reviews | Center the stars above a balanced, regular-weight quote, 24 to 40 pixels. Follow it with the author and italic book title. Crossfade reviews over 700 ms and reserve the tallest height. Omit visible controls and counters. |
| Feature | A quiet 14 pixel label with its icon above one statement in copy-18 |
| Accordion | Rows in copy-18 without lines or numbers, each with a 16 pixel chevron. A closed row turns light gray under the pointer, with a radius of 6. The answer lines up with the question. |
| Format icons | The files that go in are white outlines. The EPUB that comes out is black. |

## Icons

Use Lucide, which matches the thin, square drawing of Geist icons. Draw at 16 pixels beside text and 24 in a tile, in the text color or muted-foreground. Icons are never filled with color or placed on a colored tile, except to show an error, a success or a warning.

## Words

Prefer a component to a sentence. Show counts as facts and short properties as tags, and put background help behind an info button. Errors, warnings about losing work or files, changes to the manuscript and choices that end up in the book always stay visible.

Geist and BookHiiv agree on most of these. BookHiiv keeps its own rules where they differ.

- Use “we” for the service in visitor copy. Use eBook for the reading experience and EPUB for the file. Identify what changes and what can be undone. Explain actual options and let authors know when an action removes a previous download.
- Title case for headings, labels, buttons and options. Sentences for everything else.
- Name the action, such as Delete Files. Never OK, Confirm or Submit.
- Errors say what happened, then what to do. No apology and no “Something went wrong”.
- Leave out “successfully” and “please”.
- Geist writes dialog titles as statements. BookHiiv asks a question, such as Delete Your Files?, and answers it with the buttons.

## Changing it

Change a value in style.css and in the table above together. Add a role before using a new color. Check text at 4.5 to 1 and control edges and focus rings at 3 to 1. Check the five steps at 390 and 1440 pixels.
