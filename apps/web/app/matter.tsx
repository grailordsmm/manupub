import { ChoiceCard, joined } from "@/components/choice-card";
import { Section } from "@/components/section";
import { RadioGroup } from "@/components/ui/radio-group";
import { Switch } from "@/components/ui/switch";
import { PageEditor } from "./page-editor";
import { hasText, pageLabels, pageValue } from "./api";
import type { Workspace } from "./useBook";

const row =
  "flex min-h-14 items-center justify-between gap-4 text-sm font-medium";

/* Only for PDFs with double pages, which are too small to read on phones. */
function PageView({ w }: { w: Workspace }) {
  return (
    <Section title="Page View">
      <p className="mb-5 text-sm text-muted-foreground">
        Both keep the same design and quality. Only the page size changes.
      </p>
      <RadioGroup
        aria-label="Page View"
        className={joined + " @md:grid-cols-2"}
        value={w.settings!.pageView || "single"}
        onValueChange={(v) =>
          w.change({ pageView: v === "spreads" ? "spreads" : "single" })
        }
      >
        <ChoiceCard value="single" title="Single Pages">
          <p className="mt-1 text-muted-foreground">
            Best for phones and e-readers. Tablets can show two pages side by
            side.
          </p>
        </ChoiceCard>
        <ChoiceCard value="spreads" title="Double Pages">
          <p className="mt-1 text-muted-foreground">
            Keeps both pages together. Best for tablets and computers.
          </p>
        </ChoiceCard>
      </RadioGroup>
    </Section>
  );
}

export function ExtraPages({ w, tried }: { w: Workspace; tried: boolean }) {
  const s = w.settings!;
  if (s.mode === "preserve_layout")
    return w.info!.fixedPlan?.spreadPages?.length ? <PageView w={w} /> : null;
  const missing = s.mode === "apply_template" ? w.info!.pages || [] : [];
  const running = w.info!.runningMatter;
  const ocr = w.info!.ocrReview;
  if (!missing.length && !running && !ocr?.count) return null;
  const chosen = s.pages || [];
  return (
    <Section optional title="Book Pages" className="pages" flush>
      <>
        {missing.map((id) => {
          const active = chosen.includes(id);
          const value = pageValue(s, id, w.info!);
          const invalid = tried && !hasText(value);
          const field = id + "Text";
          const existing = !!w.info!.existingPages?.[id];
          const name =
            id === "copyright"
              ? "Copyright Page"
              : id === "about-the-author"
                ? "Author Bio"
                : pageLabels[id];
          const action = (existing ? "Edit " : "Add ") + name;
          return (
            <div key={id} className="px-(--pad)">
              <div className={row}>
                <span id={id + "Label"}>{action}</span>
                <Switch
                  id={id + "Page"}
                  aria-labelledby={id + "Label"}
                  aria-describedby={
                    existing && active ? id + "Hint" : undefined
                  }
                  checked={active}
                  aria-controls={active ? field : undefined}
                  onCheckedChange={(on) =>
                    w.change({
                      pages: on
                        ? [...chosen, id]
                        : chosen.filter((p) => p !== id),
                      ...(on &&
                        id === "copyright" && {
                          pageText: { ...s.pageText, copyright: value },
                        }),
                    })
                  }
                />
              </div>
              {existing && active && (
                <p
                  className="pb-2 text-sm text-muted-foreground"
                  id={id + "Hint"}
                >
                  Your edits replace this page’s text in the EPUB. Turn this off
                  to keep the original text.
                </p>
              )}
              {active &&
                (id === "title" ? (
                  <p id={field} className="pb-3 text-sm text-muted-foreground">
                    The title page uses the title, author and publisher from
                    Book Details.
                  </p>
                ) : (
                  <div className="pt-1 pb-4">
                    {!existing && id === "copyright" && (
                      <p className="text-sm mb-2">
                        Check the year and name before converting. This notice
                        won’t update if you change the author later.
                      </p>
                    )}
                    <PageEditor
                      id={field}
                      label={pageLabels[id]}
                      invalid={invalid}
                      value={value}
                      onChange={(body) =>
                        w.change({
                          pageText: { ...s.pageText, [id]: body },
                        })
                      }
                    />
                    {invalid && (
                      <p
                        id={field + "Error"}
                        className="mt-2 text-sm text-destructive"
                      >
                        Enter text or turn off this section.
                      </p>
                    )}
                  </div>
                ))}
            </div>
          );
        })}
        {!!ocr?.count && (
          <details className="px-(--pad) py-3 text-sm">
            <summary>Check {ocr.count} uncertain scanned words</summary>
            <p>
              {ocr.words?.length
                ? "Compare each piece of the scan with the word we read. To correct one, fix the PDF or its source file and upload it again."
                : `First ${ocr.locations.length} locations, in points from the top left of the PDF page.`}
            </p>
            {!!ocr.words?.length && (
              <ul className="my-3 divide-y divide-border">
                {ocr.words.map((word, i) => (
                  <li
                    key={i}
                    className="flex flex-wrap items-center gap-3 py-2"
                  >
                    {/* eslint-disable-next-line @next/next/no-img-element */}
                    <img
                      src={word.image}
                      alt={"Scan of page " + word.page}
                      className="max-h-10 max-w-full border border-border"
                    />
                    <span>
                      We read <q>{word.text}</q> on page {word.page}
                    </span>
                  </li>
                ))}
              </ul>
            )}
            {!ocr.words?.length &&
              ocr.locations.map((item, i) => (
                <p key={i}>
                  Page {item.page} · {item.xPt} across, {item.yPt} down ·{" "}
                  {Math.round(item.confidence)}% OCR confidence
                </p>
              ))}
          </details>
        )}
        {running && (
          <div className="px-(--pad)">
            <div className={row}>
              <span id="removeRunningLabel">
                Remove Repeated Headers, Footers and Page Numbers
                <small className="block">
                  {w.info!.runningMatter?.pages} pages{" "}
                  {w.info!.runningMatter?.example && (
                    <q>{w.info!.runningMatter.example}</q>
                  )}
                </small>
              </span>
              <Switch
                id="removeRunning"
                aria-labelledby="removeRunningLabel"
                checked={s.removeRunning ?? true}
                onCheckedChange={(removeRunning) => w.change({ removeRunning })}
              />
            </div>
          </div>
        )}
      </>
    </Section>
  );
}
