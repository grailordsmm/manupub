import { useEffect, useRef, useState, type ReactNode } from "react";
import { ArrowLeft, ArrowRight, ImagePlus, Pencil, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { ChoiceCard, joined } from "@/components/choice-card";
import { Facts } from "@/components/facts";
import { Info } from "@/components/info";
import { Notes } from "@/components/notes";
import { Tag } from "@/components/tag";
import { FormField } from "@/components/form-field";
import { BookPage, PlainPage } from "@/components/book-page";
import { Process } from "@/components/process";
import { Section } from "@/components/section";
import { Stages } from "@/components/stages";
import { Workbench } from "@/components/workbench";
import { Checkbox } from "@/components/ui/checkbox";
import { Input } from "@/components/ui/input";
import {
  NativeSelect,
  NativeSelectOption,
} from "@/components/ui/native-select";
import { Progress } from "@/components/ui/progress";
import { RadioGroup } from "@/components/ui/radio-group";
import { Spinner } from "@/components/ui/spinner";
import {
  request,
  bytes,
  converting,
  keepsPackage,
  labels,
  languages,
  selectedPages,
  hasText,
  notices,
  material,
  plural,
  reading,
  validIsbn,
  type Chapter,
  type Meta,
  type Settings,
} from "./api";
import type { Workspace } from "./useBook";
import { Challenge } from "./challenge";
import { ExtraPages } from "./matter";
import { FontChoices } from "./fonts";
import { Reader, type Edition } from "./reader";
import { Result } from "./result";
import genres from "./templates.json";
const descriptions: Record<string, string> = {
  apply_template:
    "Choose a design for headings, fonts and spacing. Readers can resize the text.",
  preserve_formatting:
    "Keep your text styles where possible. Readers can resize the text, so line and page breaks may change.",
  preserve_layout:
    "Keep each PDF page as an image. Readers can zoom in, but they can’t resize the text.",
};
function Languages({ value }: { value: string }) {
  return (
    <>
      {!languages.some(([code]) => code === value) && value && (
        <NativeSelectOption value={value}>{value}</NativeSelectOption>
      )}
      {languages.map(([code, name]) => (
        <NativeSelectOption key={code} value={code}>
          {name}
        </NativeSelectOption>
      ))}
    </>
  );
}
export function Heading({
  children,
  lead,
}: {
  children: ReactNode;
  lead?: ReactNode;
}) {
  return (
    <div className="mb-6">
      <h1 tabIndex={-1} className="heading-28 sm:heading-32">
        {children}
      </h1>
      {lead && (
        <p className="mt-2 max-w-[65ch] text-muted-foreground">{lead}</p>
      )}
    </div>
  );
}
function StartOver({ w, className }: { w: Workspace; className?: string }) {
  return (
    <Button
      type="button"
      variant="outline"
      className={className}
      disabled={w.busy}
      onClick={async () => {
        if (
          await w.ask({
            title: "Delete This Book and Start Over?",
            body:
              (w.result
                ? "Save your current EPUB first. This removes your upload, cover, edits and finished EPUB."
                : "This removes your upload, cover and edits.") +
              " This can’t be undone.",
            action: "Delete and Start Over",
            cancel: "Keep This Book",
          })
        )
          w.reset();
      }}
    >
      Start Over
    </Button>
  );
}
/* The same buttons end every step: Back on the left, the next action on the
   right. */
function Actions({
  back,
  disabled,
  w,
  children,
}: {
  back?: () => void;
  disabled?: boolean;
  w: Workspace;
  children: ReactNode;
}) {
  return (
    <>
      {back && (
        <Button
          type="button"
          variant="ghost"
          className="px-3"
          aria-label={w.step === 3 ? "Back to Format" : "Back to Download"}
          disabled={disabled}
          onClick={back}
        >
          <ArrowLeft />
          <span className="@max-[27rem]:hidden">Back</span>
        </Button>
      )}
      <div className="ml-auto flex min-w-0 items-center justify-end gap-2 max-md:flex-1 max-md:[&>button:last-child]:flex-1">
        <StartOver w={w} className="px-4" />
        {children}
      </div>
    </>
  );
}
/* The right side when conversion leaves every page as it is. */
function Unchanged({ w }: { w: Workspace }) {
  return (
    <div className="flex h-full flex-col items-center justify-center gap-5 p-6">
      <div className="w-40 md:w-full md:max-w-72" aria-hidden="true">
        <TitlePage w={w} />
      </div>
      <p className="max-w-72 text-center text-sm text-muted-foreground">
        You’ll be able to preview the fixed pages after conversion.
      </p>
    </div>
  );
}
function Next({ onClick }: { onClick?: () => void }) {
  return (
    <Button aria-label="Review Details" onClick={onClick}>
      <span className="@max-[24rem]:hidden">Review Details</span>
      <span className="@min-[24rem]:hidden">Details</span>
      <ArrowRight />
    </Button>
  );
}
/* What the visitor decides once the file has been read. */
function next(name: string) {
  return /\.docx?$/i.test(name)
    ? "Next, choose a template or keep your formatting."
    : "Next, you’ll see the options available for this book.";
}
function UploadStep({ w }: { w: Workspace }) {
  const file = w.file!;
  const type = file.name.split(".").pop()?.toUpperCase();
  // The job exists once the upload ends, and analysis starts right away.
  const analyzing = !!w.job;
  const sending = w.progress !== null;
  const waiting = !sending && !analyzing;
  return (
    <Process
      page={<PlainPage busy={!waiting} />}
      title={
        analyzing
          ? "Reading Your File"
          : sending
            ? "Uploading Your File"
            : "Upload Your File"
      }
      lead={
        <>
          <span className="block font-medium text-foreground">{file.name}</span>
          <span className="mt-3 flex flex-wrap gap-1.5">
            <Tag>{bytes(file.size)}</Tag>
            <Tag>
              {type}
              {type !== "EPUB" && (
                <>
                  <ArrowRight aria-hidden="true" className="size-3.5" />
                  <span className="sr-only">to</span>
                  EPUB
                </>
              )}
            </Tag>
          </span>
        </>
      }
    >
      {sending && (
        <div className="mt-8 flex items-center gap-4">
          <Progress aria-label="Upload progress" value={w.progress!} />
          <span className="w-11 text-right font-medium tabular-nums">
            {w.progress}%
          </span>
        </div>
      )}
      {analyzing && <Working w={w} steps={reading} />}
      {waiting && /\.pdf$/i.test(file.name) && (
        <div className="mt-8">
          <FormField label="PDF Language" hintId="pdfHelp">
            <NativeSelect
              value={w.language}
              disabled={w.busy}
              onChange={(e) => w.setLanguage(e.target.value)}
            >
              <NativeSelectOption value="">
                Detect Automatically
              </NativeSelectOption>
              <Languages value={w.language} />
            </NativeSelect>
          </FormField>
          <p id="pdfHelp" className="mt-2 text-sm text-muted-foreground">
            If we can’t detect the language, we’ll use English. Choose the
            language to help us read scans and join split words.
          </p>
        </div>
      )}
      {!waiting && (
        <p className="mt-5 text-sm text-muted-foreground">
          {sending
            ? "Keep this page open until the upload finishes."
            : next(file.name)}
        </p>
      )}
      {w.caps?.siteKey && !analyzing && (
        <div className="mt-6">
          <Challenge
            key={w.challenge}
            siteKey={w.caps.siteKey}
            onToken={w.setProof}
          />
        </div>
      )}
      <div className="mt-7 flex flex-wrap gap-3">
        {analyzing && w.active && (
          <Button variant="outline" disabled={w.busy} onClick={w.cancel}>
            {w.step === 1 ? "Stop File Check" : "Stop Conversion"}
          </Button>
        )}
        {sending && (
          <Button variant="outline" onClick={w.stopUpload}>
            Cancel Upload
          </Button>
        )}
        {waiting && (
          <>
            <Button
              disabled={w.busy || (!!w.caps?.siteKey && !w.proof)}
              onClick={() => w.start()}
            >
              {w.error ? "Retry Upload" : "Upload File"}
              <ArrowRight />
            </Button>
            <Button
              variant="outline"
              disabled={w.busy}
              onClick={() => w.reset()}
            >
              Remove File
            </Button>
          </>
        )}
      </div>
    </Process>
  );
}
/* The stages of the running job. Only the current one is announced. */
function Working({ w, steps }: { w: Workspace; steps: string[] }) {
  const state = w.job!.state;
  const [repairSeen, setRepairSeen] = useState(false);
  useEffect(() => {
    if (state === "repairing") setRepairSeen(true);
  }, [state]);
  const status = (s: string) =>
    s === "validating_epub" && state === "repairing"
      ? w.stageName("repairing")
      : s === "validating_epub" && repairSeen
        ? "Rechecking the EPUB"
        : w.stageName(s);
  // A repair belongs to the test that asked for it.
  const at = steps.indexOf(state === "repairing" ? "validating_epub" : state);
  return (
    <div className="mt-7">
      <Stages names={steps.map(status)} at={Math.max(0, at)} />
      <p role="status" className="sr-only">
        {status(state) || "Starting"}
      </p>
      {w.offline && (
        <p className="mt-4 text-muted-foreground">
          Connection lost. We’re trying to reconnect. You don’t need to upload
          again.
        </p>
      )}
    </div>
  );
}
/* What the analysis counted. */
function Counts({ w }: { w: Workspace }) {
  const a = w.info!;
  const chapters = (a.chapters?.[w.settings!.mode] || []).filter(
    (r) => r.detected,
  ).length;
  return (
    <Facts
      className="border-b-0"
      items={[
        ["Pages", a.counts.pages],
        ["Sections", chapters],
        ["Words", a.counts.words],
        ["Pictures", a.layout?.fixed ? 0 : a.counts.images],
      ]}
    />
  );
}
/* Why it opens on the format it does. */
function Findings({ w }: { w: Workspace }) {
  const a = w.info!;
  return (
    <>
      {a.format === "epub"
        ? !a.modes.includes("apply_template")
          ? a.modes.includes("preserve_layout")
            ? "This EPUB keeps its fixed pages and original details."
            : "We can check this EPUB and keep its design. Templates and book detail edits aren’t available for this file."
          : w.settings!.mode === "apply_template"
            ? "A new design is selected. To check this EPUB and keep its look, choose Keep My Formatting."
            : "We’ll check the EPUB and fix supported errors while keeping its design."
        : a.layout?.fixed && !w.caps?.inputs.includes("pdf")
          ? "The pictures and text share the page. Images may move as the text adjusts."
          : a.reason}
    </>
  );
}
const templateNames = new Map(
  genres.flatMap((c) => c.templates.map((t) => [t.id, t.name])),
);
function Choice({ s }: { s: Settings }) {
  const [label, value] =
    s.mode === "apply_template"
      ? ["Template", templateNames.get(s.template!) ?? s.template]
      : s.mode === "preserve_layout"
        ? ["Page Layout", "Original"]
        : ["Formatting", "Original"];
  return (
    <span className="inline-flex items-center gap-2">
      {label}: <Tag>{value}</Tag>
    </span>
  );
}
function FormatStep({ w }: { w: Workspace }) {
  const a = w.info!,
    s = w.settings!;
  // Added pages and corrected details show here as well.
  const edition = useEdition(w, useCover(w));
  const offered = genres
    .map((c) => ({
      ...c,
      templates: c.templates.filter((t) => a.templates.includes(t.id)),
    }))
    .filter((c) => c.templates.length);
  const menuGenres = offered
    .slice()
    .sort((a, b) => a.name.localeCompare(b.name, "en"));
  const collection =
    offered.find((c) => c.templates.some((t) => t.id === s.template)) ||
    offered[0];
  // Header, page number and contents changes are routine for an eBook.
  const relevant = a.warnings.filter(({ code }) => {
    if (a.format === "epub" && s.mode !== "apply_template")
      return !material(code);
    if (a.format === "pdf" && s.mode === "preserve_layout") return false;
    return code !== "epub_review";
  });
  const changes = notices(relevant.filter((v) => material(v.code)));
  const notes = notices(
    relevant.filter((v) => !material(v.code)),
    ["print_margins", "saved_toc", "running_matter", "fixed_only"],
  );
  function describe(id: string) {
    const epub = a.format === "epub";
    if (a.modes.includes(id))
      return epub && id !== "apply_template"
        ? id === "preserve_layout"
          ? "We’ll check the fixed pages and fix supported errors if needed."
          : "We’ll check the EPUB and fix supported errors while keeping its design."
        : descriptions[id];
    if (!epub)
      return id === "preserve_layout"
        ? "Word files use flowing text." +
            (w.caps?.inputs.includes("pdf")
              ? " To keep the page layout, upload a PDF."
              : "")
        : "We couldn’t reliably separate the text from the page layout. Only fixed pages are available.";
    if (id === "apply_template")
      return "This EPUB has content a new design can’t carry over.";
    return id === "preserve_layout"
      ? "This EPUB has flowing text, so there are no fixed pages to keep."
      : "This EPUB has fixed pages.";
  }
  const template = s.mode === "apply_template";
  const design = collection?.templates.find((t) => t.id === s.template);
  return (
    <Workbench
      preview={
        s.mode === "preserve_layout" ? (
          <Unchanged w={w} />
        ) : (
          <Reader
            key={s.mode}
            path={`/api/preview/${w.job!.id}?draft=true${template ? "" : "&own=true"}`}
            design={(template && s.template) || undefined}
            edition={!template && a.format === "epub" ? undefined : edition}
            start="chapter"
            failure={
              template
                ? "We couldn’t open the preview. You can still choose a template."
                : "We couldn’t open the preview. You can still continue."
            }
          />
        )
      }
      actions={
        <Actions w={w}>
          <Next onClick={() => w.go(3)} />
        </Actions>
      }
    >
      <Heading lead={<Findings w={w} />}>
        {a.modes.length === 1 ? "Available Format" : "Choose Your eBook Format"}
      </Heading>
      <Counts w={w} />
      <RadioGroup
        data-flush
        aria-label="Format"
        className={joined}
        value={s.mode}
        onValueChange={(mode) =>
          w.change({
            mode,
            template: s.template || a.template || "fiction-hearth",
          })
        }
      >
        {Object.entries(labels).map(([id, label]) => (
          <ChoiceCard
            key={id}
            value={id}
            title={label}
            disabled={!a.modes.includes(id)}
            aside={
              <Tag>
                {!a.modes.includes(id)
                  ? "Not Available"
                  : id === "preserve_layout"
                    ? "Fixed Pages"
                    : "Resizable Text"}
              </Tag>
            }
          >
            {(s.mode === id || !a.modes.includes(id)) && (
              <span className="mt-1 block pl-[1.625rem] text-sm text-muted-foreground">
                {describe(id)}
              </span>
            )}
            {s.mode === id && ["doc", "docx"].includes(a.format) && (
              <span className="mt-2 block pl-[1.625rem] text-sm text-muted-foreground">
                Chapters or scene breaks look wrong? See the{" "}
                <a
                  href="/formatting-guidelines/"
                  target="_blank"
                  className="text-foreground underline underline-offset-4"
                >
                  formatting guidelines
                  <span className="sr-only"> (opens in a new tab)</span>
                </a>
                .
              </span>
            )}
          </ChoiceCard>
        ))}
      </RadioGroup>
      {template && (
        <Section title="Choose a Template">
          <div className="grid gap-4">
            <FormField label="Browse Templates by Genre">
              <NativeSelect
                value={collection?.id}
                onChange={(e) =>
                  w.change({
                    template: offered.find((c) => c.id === e.target.value)!
                      .templates[0].id,
                  })
                }
              >
                {menuGenres.map((c) => (
                  <NativeSelectOption key={c.id} value={c.id}>
                    {c.name}
                  </NativeSelectOption>
                ))}
              </NativeSelect>
            </FormField>
            <RadioGroup
              aria-label="Template"
              className={joined + " grid-cols-2"}
              value={s.template || ""}
              onValueChange={(template) => w.change({ template })}
            >
              {collection?.templates.map((t) => (
                <ChoiceCard
                  key={t.id}
                  value={t.id}
                  title={t.name}
                  className="last:odd:col-span-2"
                />
              ))}
            </RadioGroup>
            {design && (
              <p className="text-sm text-muted-foreground">
                {design.description}
              </p>
            )}
          </div>
        </Section>
      )}
      {changes.length > 0 && (
        <Section title="Changes to Your Book">
          <ul className="list-disc pl-5 text-sm space-y-2">
            {changes.map((v) => (
              <li key={v}>{v}</li>
            ))}
          </ul>
          {a.format === "epub" && (
            <p className="mt-2 text-sm">
              To keep the original features, choose Keep My Formatting.
            </p>
          )}
        </Section>
      )}
      <Notes title="Worth Checking" items={notes} />
    </Workbench>
  );
}
function ChapterRow({ w, row }: { w: Workspace; row: Chapter }) {
  const s = w.settings!;
  const [editing, setEditing] = useState(false);
  const before = useRef("");
  const trigger = useRef<HTMLButtonElement>(null);
  const checked = s.chapters?.[row.id] ?? row.detected;
  const typed = s.chapterNames?.[row.id] ?? row.label;
  const name = typed.trim() || row.label;
  const rename = (value: string) =>
    w.change({ chapterNames: { ...s.chapterNames, [row.id]: value } });
  const close = () => {
    setEditing(false);
    // The button returns once the text box is gone.
    requestAnimationFrame(() => trigger.current?.focus());
  };
  return (
    <li className="flex min-h-14 items-center gap-2 px-(--pad) py-1">
      <label className="flex min-h-11 min-w-0 flex-1 items-center gap-3 text-sm">
        <Checkbox
          aria-label={name}
          aria-describedby={row.reviewReason ? "reason-" + row.id : undefined}
          checked={checked}
          onCheckedChange={(on) => {
            const wordOverrides = { ...s.wordOverrides };
            delete wordOverrides[row.id];
            w.change({
              wordOverrides,
              chapters: { ...s.chapters, [row.id]: on === true },
            });
          }}
        />
        {!editing && (
          <span className="min-w-0 wrap-anywhere">
            {name}
            {row.reviewReason && (
              <span
                id={"reason-" + row.id}
                className="block text-xs text-muted-foreground"
              >
                {row.detected ? "Check this heading" : "Suggested"}.{" "}
                {row.reviewReason}
              </span>
            )}
            {checked && name !== row.label && (
              <span className="block text-sm text-muted-foreground">
                Original entry: {row.label}
              </span>
            )}
          </span>
        )}
        {editing && (
          <Input
            autoFocus
            aria-label={"New name for " + row.label}
            maxLength={300}
            placeholder={row.label}
            value={typed}
            onFocus={(e) => e.target.select()}
            onChange={(e) => rename(e.target.value)}
            onBlur={() => setEditing(false)}
            onKeyDown={(e) => {
              if (e.nativeEvent.isComposing) return;
              if (e.key === "Escape") rename(before.current);
              if (e.key === "Enter" || e.key === "Escape") {
                e.preventDefault();
                close();
              }
            }}
          />
        )}
      </label>
      {row.reviewReason && !editing && (
        <Info
          text={row.detected ? "Check" : "Suggested"}
          label={"Why to check " + name}
        >
          {row.reviewReason}
        </Info>
      )}
      {checked && !editing && (
        <Button
          ref={trigger}
          type="button"
          variant="ghost"
          size="icon-sm"
          title="Rename"
          className="text-muted-foreground"
          aria-label={"Rename " + name + " in the table of contents"}
          onClick={() => {
            before.current = typed;
            setEditing(true);
          }}
        >
          <Pencil aria-hidden="true" />
        </Button>
      )}
    </li>
  );
}
type RoleRow = {
  similarGroup?: number;
  id: string;
  role: string;
  reason: string;
  excerpt: string;
  editable: boolean;
  confidence: string;
  region: number;
  sourceStyle?: string;
};
const OUTLINE = [
  "book-title",
  "part-title",
  "chapter-number",
  "chapter-title",
  "chapter-subtitle",
  "section-title",
  "subheading",
];
function CompareStructure({ w, rows }: { w: Workspace; rows: RoleRow[] }) {
  const s = w.settings!;
  const found = rows
    .filter((r) => r.excerpt)
    .map((r) => {
      const chosen = s.chapters?.[r.id];
      const role =
        s.wordOverrides?.[r.id] ||
        (chosen
          ? "chapter-title"
          : chosen === false && r.role === "chapter-title"
            ? "body-paragraph"
            : r.role);
      return { ...r, now: role, name: s.chapterNames?.[r.id] || r.excerpt };
    })
    .filter(
      (r) =>
        OUTLINE.includes(r.now) ||
        OUTLINE.includes(r.role) ||
        /heading|title/i.test(r.sourceStyle || ""),
    );
  if (!found.length) return null;
  return (
    <details className="py-2">
      <summary>Compare your file with the eBook ({found.length} lines)</summary>
      <div className="max-h-96 overflow-auto" tabIndex={0}>
        <table className="my-2 w-full text-left">
          <thead>
            <tr>
              <th scope="col" className="py-1 pr-3">
                In your file
              </th>
              <th scope="col" className="py-1">
                In the eBook
              </th>
            </tr>
          </thead>
          <tbody>
            {found.map((r) => (
              <tr key={r.id} className="border-t border-border align-top">
                <td className="py-2 pr-3 break-words">
                  {r.excerpt}
                  <small className="block">{r.sourceStyle || "no style"}</small>
                </td>
                <td className="py-2 break-words">
                  {r.name}
                  <small className="block">
                    {r.now.replaceAll("-", " ")}
                    {r.now !== r.role && " (your change)"}
                  </small>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </details>
  );
}
function ReviewRoles({ w }: { w: Workspace }) {
  const [data, setData] = useState<{
    wordReview: RoleRow[];
    wordRoles: string[];
  }>();
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(0);
  const [error, setError] = useState(false);
  const [group, setGroup] = useState<number>();
  const s = w.settings!;
  const edits = s.wordOverrides || {};
  const rows =
    data?.wordReview?.filter(
      (r) =>
        (!group || r.similarGroup === group) &&
        r.editable &&
        r.excerpt &&
        (r.excerpt + " " + r.role).toLowerCase().includes(search.toLowerCase()),
    ) || [];
  const offered = new Set(w.info?.chapters?.[s.mode]?.map((r) => r.id));
  const size = 12;
  return (
    <details
      className="px-(--pad) py-3 text-sm"
      onToggle={async (e) => {
        if (!e.currentTarget.open || data || !w.job) return;
        try {
          setError(false);
          setData(
            await request<{ wordReview: RoleRow[]; wordRoles: string[] }>(
              "analysis/" + w.job.id,
            ),
          );
        } catch {
          setError(true);
        }
      }}
    >
      <summary>
        Review paragraph roles ({Object.keys(edits).length} changes)
      </summary>
      {error ? (
        <p>Could not load the paragraphs. Close and reopen to retry.</p>
      ) : !data ? (
        <p>Loading paragraphs…</p>
      ) : (
        <>
          <p className="my-2">
            Use Chapters and Sections for chapter starts. These changes apply
            when you convert.
          </p>
          <CompareStructure w={w} rows={data.wordReview || []} />
          <Input
            aria-label="Search paragraphs"
            placeholder="Search text or role"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(0);
            }}
          />
          {group && (
            <div className="flex flex-wrap gap-3 py-2">
              <button
                type="button"
                className="underline"
                onClick={() => {
                  setGroup(undefined);
                  setPage(0);
                }}
              >
                Show all paragraphs
              </button>
              {rows.length > 1 && rows.length <= 1000 && (
                <NativeSelect
                  aria-label="Apply role to matching paragraphs"
                  value=""
                  onChange={(e) => {
                    const role = e.target.value;
                    if (
                      !role ||
                      !window.confirm(
                        "Apply " +
                          role.replaceAll("-", " ") +
                          " to " +
                          rows.length +
                          " matching paragraphs?",
                      )
                    )
                      return;
                    const next = { ...edits },
                      chapters = { ...s.chapters };
                    for (const r of rows) {
                      next[r.id] = role;
                      if (offered.has(r.id))
                        chapters[r.id] = role === "chapter-title";
                    }
                    if (Object.keys(next).length > 1000) {
                      w.setError("Select fewer paragraphs to edit at once.");
                      return;
                    }
                    w.change({ wordOverrides: next, chapters });
                  }}
                >
                  <NativeSelectOption value="">
                    Apply to {rows.length} matches
                  </NativeSelectOption>
                  {[
                    "chapter-title",
                    "section-title",
                    "subheading",
                    "body-paragraph",
                    "quote",
                    "verse",
                    "caption",
                  ].map((value) => (
                    <NativeSelectOption key={value} value={value}>
                      {value.replaceAll("-", " ")}
                    </NativeSelectOption>
                  ))}
                </NativeSelect>
              )}
            </div>
          )}
          {rows.slice(page * size, (page + 1) * size).map((r) => (
            <div key={r.id} className="block py-2">
              <span className="block break-words">{r.excerpt}</span>
              <small className="block">
                In your file: {r.sourceStyle || "no style"}. In the eBook:{" "}
                {(edits[r.id] || r.role).replaceAll("-", " ")}. {r.reason}
              </small>
              <NativeSelect
                aria-label={"Role for " + r.excerpt}
                value={edits[r.id] || ""}
                onChange={(e) => {
                  const next = { ...edits };
                  if (e.target.value) next[r.id] = e.target.value;
                  else delete next[r.id];
                  const chapters = { ...s.chapters };
                  if (offered.has(r.id)) {
                    if (e.target.value)
                      chapters[r.id] = e.target.value === "chapter-title";
                    else delete chapters[r.id];
                  }
                  w.change({ wordOverrides: next, chapters });
                }}
              >
                <NativeSelectOption value="">
                  Automatic · {r.role}
                </NativeSelectOption>
                {data.wordRoles
                  .filter(
                    (v) =>
                      !offered.has(r.id) ||
                      [
                        "chapter-title",
                        "section-title",
                        "subheading",
                        "quote",
                        "verse",
                        "body-paragraph",
                        "caption",
                        "scene-break",
                      ].includes(v),
                  )
                  .map((v) => (
                    <NativeSelectOption key={v} value={v}>
                      {v.replaceAll("-", " ")}
                    </NativeSelectOption>
                  ))}
              </NativeSelect>
              {!group && r.similarGroup && (
                <button
                  type="button"
                  className="block py-1 underline"
                  onClick={() => {
                    setSearch("");
                    setPage(0);
                    setGroup(r.similarGroup);
                  }}
                >
                  Review similar paragraphs
                </button>
              )}
            </div>
          ))}
          <div className="flex justify-between py-2">
            <button
              type="button"
              disabled={!page}
              onClick={() => setPage(page - 1)}
            >
              Previous
            </button>
            <span>{rows.length} matches</span>
            <button
              type="button"
              disabled={(page + 1) * size >= rows.length}
              onClick={() => setPage(page + 1)}
            >
              Next
            </button>
          </div>
        </>
      )}
    </details>
  );
}
function Chapters({ w }: { w: Workspace }) {
  const s = w.settings!;
  const [showMore, setShowMore] = useState(false);
  const offered = w.info!.chapters?.[s.mode] || [];
  if (s.mode === "preserve_layout" || keepsPackage(w.info!, s)) return null;
  if (!offered.length)
    return (
      <Section title="Chapters and Sections">
        <p className="text-sm">
          There are no chapter choices for this format. Check the table of
          contents in your finished EPUB.
        </p>
      </Section>
    );
  const primary = offered.filter(
    (r) => r.detected || r.reviewReason || s.chapters?.[r.id],
  );
  const rows = showMore || !primary.length ? offered : primary;

  const kept = rows.filter((r) => s.chapters?.[r.id] ?? r.detected).length;
  if (!rows.length)
    return (
      <Section title="Chapters and Sections" className="chapters">
        <p className="text-sm text-muted-foreground">
          We couldn’t identify chapter headings. You can still convert this
          book. To add chapters, put each heading on its own line in the
          original file and upload it again.
        </p>
      </Section>
    );
  return (
    <Section
      title="Chapters and Sections"
      className="chapters"
      flush
      lead="Select the headings that start a chapter or section."
      info={
        <Info label="About chapters">
          <p>Clearing a box keeps the words in your book.</p>
          <p>The pencil renames a chapter in the table of contents only.</p>
          <p>
            The preview shows chapter breaks. Check final styling after
            conversion.
          </p>
        </Info>
      }
      aside={
        <Tag className="whitespace-nowrap tabular-nums">
          {kept} of {rows.length}
          <span className="sr-only"> selected</span>
        </Tag>
      }
    >
      {primary.length > 0 && primary.length < offered.length && (
        <button
          type="button"
          className="px-(--pad) py-3 text-sm underline"
          onClick={() => setShowMore(!showMore)}
        >
          {showMore ? "Hide other headings" : "Show other possible headings"}
        </button>
      )}
      <ul className="divide-y divide-border">
        {rows.map((r) => (
          <ChapterRow key={s.mode + r.id} w={w} row={r} />
        ))}
      </ul>
    </Section>
  );
}
/* The picture as the visitor chose it, or as the server kept it. */
function useCover(w: Workspace) {
  const [image, setImage] = useState("");
  const id = w.settings!.coverId;
  useEffect(() => {
    let gone = false;
    const show = (blob: Blob) => {
      const reader = new FileReader();
      reader.onload = () => !gone && setImage(String(reader.result));
      reader.readAsDataURL(blob);
    };
    if (w.cover) show(w.cover);
    else if (id)
      fetch(`/api/cover/${w.job!.id}/${id}`)
        .then((r) => (r.ok ? r.blob() : Promise.reject()))
        .then(show)
        .catch(() => undefined);
    else setImage("");
    return () => {
      gone = true;
    };
  }, [w.cover, id]);
  return image;
}
function Cover({ w, image }: { w: Workspace; image: string }) {
  const picker = useRef<HTMLInputElement>(null);
  const [size, setSize] = useState({ width: 0, height: 0 });
  const found = w.info!.hasCover;
  const added = !!w.cover || !!w.settings!.coverId;
  const small = !!image && size.height > 0 && size.height < 1000;
  const wide = !!image && size.width > size.height;
  return (
    <Section title="Cover" optional className="cover">
      <div className="flex items-start gap-5">
        <label className="flex aspect-[2/3] w-28 shrink-0 flex-col items-center justify-center gap-2 overflow-hidden rounded-md border border-dashed border-input p-2 text-center has-[img]:border has-[img]:border-solid has-[img]:border-border has-[img]:p-0 text-sm transition-colors hover:bg-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-ring">
          <input
            ref={picker}
            type="file"
            className="sr-only"
            aria-label="Cover image"
            aria-describedby={w.coverError ? "coverError" : undefined}
            accept="image/png,image/jpeg"
            onChange={(e) => {
              const f = e.target.files?.[0];
              e.target.value = "";
              if (!f) return;
              if (!/^image\/(png|jpeg)$/.test(f.type))
                return w.setCoverError("Choose a JPG or PNG cover.");
              if (f.size > 10000000)
                return w.setCoverError(
                  "This cover exceeds 10 MB. Choose a smaller image.",
                );
              setSize({ width: 0, height: 0 });
              w.setCover(f);
              w.setCoverError("");
            }}
          />
          {image ? (
            <img
              className="size-full object-contain"
              alt="New cover"
              src={image}
              onLoad={(e) =>
                setSize({
                  width: e.currentTarget.naturalWidth,
                  height: e.currentTarget.naturalHeight,
                })
              }
              onError={() => {
                w.setCover(null);
                w.setCoverError(
                  "We couldn’t open this cover. Try a still JPG or PNG up to 60 megapixels.",
                );
              }}
            />
          ) : (
            <>
              <ImagePlus
                aria-hidden="true"
                className="size-5 text-muted-foreground"
              />
              <span className="font-medium">
                {found ? "Replace Cover" : "Choose a Cover"}
              </span>
            </>
          )}
        </label>
        <div className="min-w-0 text-sm text-muted-foreground">
          {w.coverError && (
            <p role="alert" id="coverError" className="text-destructive">
              {w.coverError}
            </p>
          )}
          {found && !added && (
            <p className="mb-3">
              Your book already has a cover. Choose a new one to replace it.
            </p>
          )}
          <ul
            aria-label="Cover requirements"
            className="flex flex-wrap gap-1.5"
          >
            {["JPG or PNG", "Up to 10 MB", "Portrait"].map((name) => (
              <li key={name}>
                <Tag>{name}</Tag>
              </li>
            ))}
          </ul>
          {small && (
            <p className="mt-2 text-warning">
              This image is {size.height} pixels tall. For a sharper cover, try
              at least 1,000 pixels.
            </p>
          )}
          {wide && (
            <p className="mt-2 text-warning">
              This image is wider than it is tall. If it includes the back cover
              or spine, crop it to the front.
            </p>
          )}
          {added && (
            <div className="mt-3 -ml-3 flex flex-wrap gap-1">
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => picker.current?.click()}
              >
                <ImagePlus />
                Change Cover
              </Button>
              <Button
                type="button"
                variant="ghost"
                size="sm"
                onClick={() => {
                  w.setCover(null);
                  w.setCoverError("");
                  w.change({ coverId: null });
                }}
              >
                <X />
                {found ? "Restore Original Cover" : "Remove Cover"}
              </Button>
            </div>
          )}
        </div>
      </div>
    </Section>
  );
}
/* Follows the form a moment later, and opens the page that a change shows on. */
function useEdition(w: Workspace, cover: string): Edition {
  const s = w.settings!,
    a = w.info!;
  const template = s.mode === "apply_template";
  const meta = s.metadata!;
  const was = {
    title: a.metadata.title || "",
    author: a.metadata.author || "",
  };
  const [rules, setRules] = useState<string>();
  const fonts = template && s.fonts ? s.fonts : null;
  const query = new URLSearchParams(
    Object.entries(fonts || {}).filter((e): e is [string, string] => !!e[1]),
  ).toString();
  useEffect(() => {
    if (!query) return setRules(undefined);
    const stop = new AbortController();
    fetch(`/api/style/${w.job!.id}?template=${s.template}&${query}`, {
      signal: stop.signal,
    })
      .then((r) => (r.ok ? r.text() : Promise.reject()))
      .then(setRules)
      // The menu can still show the local fonts.
      .catch(() => undefined);
    return () => stop.abort();
  }, [query, s.template]);
  const build = (): Edition => {
    const { pages, pageText } = selectedPages(s, a);
    const details = {
      title: meta.title.trim() || was.title || "Your Book Title",
      author: meta.author.trim() || was.author || "Author Name",
      publisher: meta.publisher.trim(),
    };
    return {
      ...(pages.includes("title") ? details : { ...was, publisher: "" }),
      pageText,
      chapters: s.chapters,
      names: s.chapterNames,
      template,
      pages,
      offered: template
        ? (a.pages || []).filter((id) => !a.existingPages?.[id])
        : [],
      existing: template ? a.existingPages : undefined,
      cover: cover || undefined,
      rules,
    };
  };
  const [edition, setEdition] = useState(build);
  const next = build();
  const print = JSON.stringify({ ...next, cover: cover.length });
  const previous = useRef<Edition | null>(null);
  useEffect(() => {
    // Compare consecutive edits so rapid changes open the last field touched.
    const old = previous.current;
    previous.current = next;
    if (!old) return;
    const show =
      next.cover !== old.cover && next.cover
        ? "cover"
        : next.pages.find((id) =>
            id === "title"
              ? !old.pages.includes(id) ||
                next.title !== old.title ||
                next.author !== old.author ||
                next.publisher !== old.publisher
              : next.pageText[id] && next.pageText[id] !== old.pageText[id],
          );
    const timer = setTimeout(() => setEdition({ ...next, show }), 350);
    return () => clearTimeout(timer);
  }, [print]);
  return edition;
}
function Preview({ w, image }: { w: Workspace; image: string }) {
  const s = w.settings!;
  const template = s.mode === "apply_template";
  const kept = keepsPackage(w.info!, s);
  const edition = useEdition(w, image);
  return (
    <Reader
      path={`/api/preview/${w.job!.id}?draft=true${template ? "" : "&own=true"}`}
      design={(template && s.template) || undefined}
      edition={kept ? undefined : edition}
      failure="We couldn’t open the preview. You can still convert the book."
    />
  );
}
function ConfigureStep({ w }: { w: Workspace }) {
  const a = w.info!,
    s = w.settings!;
  const kept = keepsPackage(a, s);
  // A cover or a new detail only shows on pages that change.
  const replacing = !!w.result;
  const verb = kept
    ? "Check EPUB"
    : replacing
      ? "Convert Again"
      : "Convert to EPUB";
  const previewed = !kept && s.mode !== "preserve_layout";
  const image = useCover(w);
  const meta = kept ? a.metadata : s.metadata || a.metadata;
  const [tried, setTried] = useState(false);
  const problems: Partial<Record<keyof Meta, string>> = kept
    ? {}
    : {
        title: meta.title?.trim() ? "" : "Enter your book’s title.",
        author: meta.author?.trim()
          ? ""
          : "Enter the author name readers should see.",
        isbn:
          !meta.isbn?.trim() || validIsbn(meta.isbn)
            ? ""
            : "Check your ISBN-10 or ISBN-13. You can also leave this field blank.",
      };
  const text = (key: keyof Meta, label: string, optional = false) => (
    <FormField
      label={label}
      required={!kept && !optional}
      className={optional ? "" : "@md:col-span-2"}
      error={tried ? problems[key] : ""}
    >
      <Input
        name={key}
        value={meta[key] || ""}
        readOnly={kept}
        maxLength={300}
        aria-required={!kept && !optional}
        onChange={(e) =>
          w.change({ metadata: { ...s.metadata!, [key]: e.target.value } })
        }
      />
    </FormField>
  );
  return (
    <form
      noValidate
      onSubmit={async (e) => {
        e.preventDefault();
        if (w.busy || w.question) return;
        const wrong = Object.entries(problems).find(([, text]) => text);
        if (wrong) {
          setTried(true);
          e.currentTarget
            .querySelector<HTMLInputElement>(`input[name=${wrong[0]}]`)
            ?.focus();
          return;
        }
        const empty = Object.entries(selectedPages(s, a).pageText).find(
          ([, value]) => !hasText(value),
        );
        if (empty) {
          setTried(true);
          document.getElementById(empty[0] + "Text")?.focus();
          return;
        }
        if (replacing) {
          const proceed = await w.ask({
            title: "Replace Your Current EPUB?",
            body: kept
              ? "Once the check starts, you can’t download this version again, even if the check fails."
              : "Once the conversion starts, you can’t download this version again, even if the conversion fails.",
            offerDownload: true,
            cancel: "Keep Editing",
            action: "Replace EPUB",
          });
          if (!proceed) return;
        }
        w.convert();
      }}
    >
      <Workbench
        preview={
          s.mode === "preserve_layout" ? (
            <Unchanged w={w} />
          ) : (
            <Preview w={w} image={image} />
          )
        }
        actions={
          <Actions w={w} disabled={w.busy} back={() => w.go(2)}>
            <Button className="px-4" disabled={w.busy} aria-label={verb}>
              {w.busy ? (
                kept ? (
                  "Checking…"
                ) : (
                  "Starting…"
                )
              ) : kept ? (
                verb
              ) : (
                <span>
                  Convert
                  <span className="@max-[27rem]:hidden">
                    {replacing ? " Again" : " to EPUB"}
                  </span>
                </span>
              )}
              {w.busy ? (
                <Spinner
                  role={undefined}
                  aria-label={undefined}
                  aria-hidden="true"
                  className="size-4"
                />
              ) : (
                <ArrowRight />
              )}
            </Button>
          </Actions>
        }
      >
        <Heading
          lead={
            <>
              <Choice s={s} />
              {kept && (
                <span className="mt-2 block text-sm">
                  {a.modes.includes("apply_template")
                    ? "These details come from your EPUB. To edit them, go back and choose Apply a Template."
                    : "This EPUB keeps its original book details."}
                </span>
              )}
            </>
          }
        >
          Review Your Book
        </Heading>
        {!kept && (
          <p className="mb-8 text-sm">
            Keep this tab open while you edit. Reloading can discard changes you
            haven’t submitted.
          </p>
        )}
        {a.reviewItems.some((i) => i.issueId === "epub_review") && (
          <p role="alert">
            We couldn’t verify this EPUB. Review the settings, then try again or
            upload a corrected copy.
          </p>
        )}
        <Section
          title="Book Details"
          className="mt-0"
          info={
            !kept && (
              <Info label="About book details">
                <p>Reading apps use these details to list your book.</p>
                <p>An existing title page stays as written.</p>
              </Info>
            )
          }
        >
          <div className="grid gap-4 @md:grid-cols-2">
            {text("title", "Title")}
            {text("author", "Author")}
            {text("publisher", "Publisher", true)}
            {text("isbn", "ISBN", true)}
            <FormField label="Book Language" className="@md:col-span-2">
              <NativeSelect
                name="language"
                disabled={kept}
                value={meta.language || ""}
                onChange={(e) =>
                  w.change({
                    metadata: { ...s.metadata!, language: e.target.value },
                  })
                }
              >
                <Languages value={meta.language || ""} />
              </NativeSelect>
            </FormField>
          </div>
        </Section>
        {previewed && a.cover && <Cover w={w} image={image} />}
        <ExtraPages w={w} tried={tried} />
        <Chapters w={w} />
        {s.mode === "apply_template" &&
          ["doc", "docx"].includes(w.info!.format) && (
            <ReviewRoles key={w.job?.id} w={w} />
          )}
        {s.mode === "apply_template" && <FontChoices w={w} />}
      </Workbench>
    </form>
  );
}
/* The book being made: its title page in the chosen design. */
function TitlePage({ w, busy }: { w: Workspace; busy?: boolean }) {
  const { info, settings: s } = w;
  if (!info || !s) return <PlainPage busy={busy} />;
  const meta =
    s.mode === "apply_template" && s.pages?.includes("title")
      ? s.metadata
      : info.metadata;
  const title = meta?.title || info.metadata.title;
  const author = meta?.author || info.metadata.author;
  return s.mode === "apply_template" && s.template && title ? (
    <BookPage design={s.template} title={title} author={author} />
  ) : (
    <PlainPage title={title} author={author} busy={busy} />
  );
}
export function Steps({ w }: { w: Workspace }) {
  const { job, step, info, settings, active } = w;
  const canRetry =
    w.file && (job?.error?.retryable || job?.state === "cancelled");
  const canReview = w.file && w.settings && step === 4;
  // A reload loses the file details, so analysis then shows a plain message.
  const analyzing =
    job &&
    (["uploaded", ...reading].includes(job.state) ||
      (job.state === "awaiting_configuration" && !info));
  if (!job || (w.file && analyzing)) return <UploadStep w={w} />;
  // Reading comes before any design, so its page stays plain.
  const page = (busy?: boolean) =>
    step === 1 ? <PlainPage busy={busy} /> : <TitlePage w={w} busy={busy} />;
  if (job.state === "ready" && !w.result) {
    return (
      <Process
        page={page(!w.transferFailed)}
        title={
          w.transferFailed
            ? "We Couldn't Transfer Your EPUB"
            : "Sending Your EPUB to This Tab"
        }
        lead={
          w.transferFailed
            ? "Check your connection and retry now. If the transfer has ended, start over with the original file."
            : "Keep this tab open. You'll be able to preview and save your EPUB here."
        }
      >
        {w.transferFailed && (
          <div className="mt-7 flex flex-wrap gap-3">
            <Button onClick={w.retryTransfer}>Retry Transfer</Button>
            <StartOver w={w} />
          </div>
        )}
      </Process>
    );
  }
  if (active || job.state === "uploaded")
    return (
      <Process
        page={page(true)}
        title={
          step === 1
            ? "Reading Your File"
            : w.native
              ? "Checking Your EPUB"
              : "Creating Your EPUB"
        }
        lead={
          step > 1 &&
          info &&
          settings && (
            <>
              <span className="mb-3 block font-medium text-foreground empty:hidden">
                {(!keepsPackage(info, settings) && settings.metadata?.title) ||
                  info.metadata.title}
              </span>
              <Choice s={settings} />
            </>
          )
        }
      >
        <Working w={w} steps={step === 1 ? reading : converting} />
        <p className="mt-5 text-sm text-muted-foreground">
          {info?.format === "pdf"
            ? "Large PDFs and scans may take longer. "
            : ""}
          Keep this tab open to receive your EPUB.
        </p>
        {active && (
          <Button
            className="mt-7 self-start"
            disabled={w.busy}
            variant="outline"
            onClick={w.cancel}
          >
            {w.step === 1 ? "Stop File Check" : "Stop Conversion"}
          </Button>
        )}
      </Process>
    );
  if (job.state === "failed" || job.state === "cancelled")
    return (
      <Process
        page={page()}
        title={
          !job.error
            ? step === 1
              ? "File Check Stopped"
              : "Conversion Stopped"
            : reading.includes(job.error.stage)
              ? "We Couldn’t Read This File"
              : "We Couldn’t Finish Your eBook"
        }
        lead={
          <>
            {job.error?.message || "Processing stopped."} The server copy was
            removed.
            {(canRetry || canReview) &&
              " Continuing uploads your original file again."}
          </>
        }
      >
        <div className="mt-7 flex flex-wrap gap-3">
          {canRetry && (
            <Button
              disabled={w.busy}
              onClick={() => w.reupload(canReview ? 4 : 2)}
            >
              {canReview ? "Retry Conversion" : "Retry File Check"}
            </Button>
          )}
          {canReview && (
            <Button
              variant="outline"
              disabled={w.busy}
              onClick={() => w.reupload(2)}
            >
              Review Settings
            </Button>
          )}
          <Button
            variant={canRetry || canReview ? "outline" : "default"}
            disabled={w.busy}
            onClick={() => w.reset()}
          >
            Choose Another File
          </Button>
        </div>
      </Process>
    );
  if (!info || !settings)
    return (
      <p role="status" className="py-16 text-center text-muted-foreground">
        Opening your book…
      </p>
    );
  if (step === 2) return <FormatStep w={w} />;
  if (step === 3) return <ConfigureStep w={w} />;
  return <Result w={w} />;
}
