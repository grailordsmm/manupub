import {
  Check,
  ChevronRight,
  CircleCheck,
  Download,
  ImagePlus,
  Layers,
  Pencil,
  RotateCw,
  Trash2,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Facts } from "@/components/facts";
import { Info } from "@/components/info";
import { Notes } from "@/components/notes";
import { Section } from "@/components/section";
import { Tag } from "@/components/tag";
import { Workbench } from "@/components/workbench";
import { bytes, keepsPackage, notices, material } from "./api";
import { Reader } from "./reader";
import type { Workspace } from "./useBook";

/* A change to make, as a row as wide as the panel. */
function Change({
  icon: Icon,
  label,
  note,
  className = "",
  onClick,
}: {
  icon: typeof Layers;
  label: string;
  note?: string;
  className?: string;
  onClick: () => void;
}) {
  return (
    <button
      type="button"
      aria-label={label}
      className={
        "flex min-h-14 w-full items-center gap-3 px-(--pad) text-left font-medium transition-colors hover:bg-accent focus-visible:outline-2 focus-visible:-outline-offset-2 focus-visible:outline-ring " +
        className
      }
      onClick={onClick}
    >
      <Icon className="size-4 shrink-0 text-muted-foreground" />
      {label}
      {note && <Tag>{note}</Tag>}
      <ChevronRight className="ml-auto size-4 shrink-0 text-muted-foreground" />
    </button>
  );
}

export function Result({ w }: { w: Workspace }) {
  const { job, info, report } = w;
  if (!job || !info) return null;
  const saved = info.lastConfig || w.settings;
  const kept = !saved || keepsPackage(info, saved);
  const choices = info.modes.length > 1;
  const title = (kept ? null : saved?.metadata?.title) || info.metadata.title;
  const issues = report?.checks.at(-1)?.messages || [];
  const recovery = job.warnings.find(
    (item) => item.code === "pdf_fixed_recovery",
  );
  const fixed =
    !!recovery ||
    report?.layout === "fixed" ||
    saved?.mode === "preserve_layout";
  const size = job.artifacts.find((a) => a.kind === "epub")?.sizeBytes || 0;
  const parts = report?.pages ?? report?.sections ?? info.counts.sections;
  const images = report?.pages ? 0 : (report?.assets ?? info.counts.images);
  // Older reports do not say, and fixed pages open with their own cover.
  const bare = !kept && info.cover && !fixed && report?.hasCover === false;
  const repairs = report?.repairs.length || 0;
  const review = Array.from(
    new Set([
      ...notices(job.warnings.filter((v) => material(v.code))),
      ...issues
        .filter((i) => i.severity?.toUpperCase() !== "INFO")
        .map((i) => {
          const detail = i.message || "";
          if (/hyperlink|fragment|reference target/i.test(detail))
            return "Check the links in your EPUB. Some may not open the intended page.";
          if (/font|stylesheet|css/i.test(detail))
            return "Check fonts and spacing in your reading app. Some styles may display differently.";
          if (/image|picture/i.test(detail))
            return "Check the images in your reading app. Some may display differently.";
          return "We found a file warning. Review the finished book in your reading app.";
        }),
    ]),
  );
  const notes = notices(
    job.warnings.filter((v) => !material(v.code)),
    ["pdf_fixed_recovery"],
  );
  const skipped = [
    (saved?.template || saved?.fonts) && "design changes",
    saved?.coverId && "the new cover",
    Object.keys(saved?.chapters || {}).length ||
    Object.keys(saved?.chapterNames || {}).length
      ? "chapter edits"
      : "",
    saved?.pages?.length ? "page edits" : "",
    saved?.removeRunning && "header removal",
  ].filter(Boolean) as string[];
  return (
    <Workbench
      preview={
        <Reader
          preview={w.result?.preview}
          fixed={fixed}
          failure="We couldn’t open the preview. Download your EPUB to review it in a reading app."
        />
      }
    >
      <h1
        tabIndex={-1}
        className="flex items-center gap-2.5 heading-28 sm:heading-32"
      >
        <CircleCheck
          aria-hidden="true"
          className="size-6 shrink-0 text-success"
        />
        {recovery
          ? "Your EPUB Uses Fixed Pages"
          : kept
            ? "Your EPUB Passed the Check"
            : "Your EPUB Is Ready"}
      </h1>
      <div className="mt-4 mb-6 flex flex-wrap items-center gap-x-3 gap-y-2">
        <h2 className="heading-16 wrap-anywhere">{title || "Your Book"}</h2>
        <Tag>
          <Check aria-hidden="true" className="size-3.5 text-success" />
          EPUBCheck Passed
        </Tag>
      </div>
      <Facts
        items={[
          ["File Size", bytes(size)],
          [report?.pages ? "Pages" : "Sections", parts],
          ["Pictures", images],
          ["Repairs", repairs],
        ]}
      />
      {!report && (
        <p role="status" className="mt-4 text-sm text-muted-foreground">
          We couldn't load the check details. You can still download your EPUB.
        </p>
      )}
      {recovery && (
        <p className="mt-4 text-sm">
          We couldn’t verify the version with resizable text. This EPUB uses
          images of the original PDF pages.
          {skipped.length > 0 &&
            " It doesn’t include " +
              new Intl.ListFormat("en").format(skipped) +
              "."}
        </p>
      )}
      {review.length > 0 && (
        <Section title="Review Before Download">
          <ul className="list-disc pl-5 text-sm">
            {review.map((v) => (
              <li key={v}>{v}</li>
            ))}
          </ul>
        </Section>
      )}
      <div className="mt-8 flex items-center gap-2 [section+&]:mt-0">
        <Button
          size="lg"
          className="flex-1"
          disabled={w.busy}
          onClick={() => w.download()}
        >
          <Download />
          Download EPUB
        </Button>
        <Info label="About your EPUB">
          <p>
            Open the EPUB in a reading app such as Apple Books or Google Play
            Books. Check the layout on the device you plan to use.
          </p>
          <p>EPUBCheck looks for technical errors in the file.</p>
        </Info>
      </div>
      <p className="mt-3 text-sm text-muted-foreground">
        Save your EPUB before you close or reload this tab. BookHiiv has removed
        the server copy.
      </p>
      {w.file && (choices || !kept) && (
        <Section
          title="Make Changes"
          flush
          lead="Choosing a change uploads your original file again."
        >
          {choices && (
            <Change
              icon={Layers}
              label={fixed ? "Change the Format" : "Change the Template"}
              onClick={() => w.reupload(2)}
            />
          )}
          {!kept && (
            <Change
              icon={Pencil}
              label="Edit Book Details"
              onClick={() => w.reupload(3)}
            />
          )}
          {bare && (
            <Change
              icon={ImagePlus}
              label="Add a Cover"
              note="No Cover Added"
              className="bare"
              onClick={() => w.reupload(3)}
            />
          )}
        </Section>
      )}
      <Notes title="Worth Checking" items={notes} />
      <div className="-mx-(--pad) mt-8 -mb-4 flex flex-wrap justify-between [section+&]:mt-0 gap-1 border-t border-border px-[calc(var(--pad)-0.75rem)] pt-4">
        <Button
          variant="ghost"
          size="sm"
          disabled={w.busy}
          onClick={async () => {
            if (
              await w.ask({
                title: "Clear This Tab and Convert Another?",
                body: "Check that you’ve saved your EPUB. We’ll delete this book and its files before you start another.",
                action: "Clear and Continue",
                cancel: "Keep This Book",
              })
            )
              w.reset();
          }}
        >
          <RotateCw />
          Convert Another
        </Button>
        <Button
          variant="ghost"
          size="sm"
          disabled={w.busy}
          onClick={async () => {
            if (
              await w.ask({
                title: "Delete This Book’s Files?",
                body: "We’ll delete your upload, edits, cover and finished EPUB. Copies on your device stay there. This can’t be undone.",
                action: "Clear Book",
                cancel: "Keep This Book",
              })
            )
              w.reset("We cleared this book from the tab.");
          }}
        >
          <Trash2 />
          Clear Book
        </Button>
      </div>
    </Workbench>
  );
}
