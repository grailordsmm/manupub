import {
  ArrowRight,
  BookOpen,
  Clock,
  File,
  Palette,
  ShieldCheck,
} from "lucide-react";
import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Button } from "@/components/ui/button";
import { BookPage } from "@/components/book-page";
import { tag } from "@/components/tag";
import type { Caps } from "./api";
import { useEffect, useState } from "react";
import { AuthorReviews } from "./author-reviews";
import { HowItWorks } from "./how-it-works";
import genres from "./templates.json";
/* Files that go in are white outlines. The EPUB that comes out is solid.
   Without a name the page is blank. */
function FileIcon({ name, width = 39 }: { name?: string; width?: number }) {
  const filled = name === "EPUB";
  return (
    <svg
      width={width}
      height={Math.round((width * 58) / 54)}
      viewBox="0 0 54 58"
      aria-hidden="true"
      className={"shrink-0 " + (filled ? "text-foreground" : "text-card")}
    >
      <path
        fill="currentColor"
        stroke={filled ? "var(--foreground)" : "var(--border-hover)"}
        d="M8 1H36L52 17V50Q52 57 45 57H8Q2 57 2 50V8Q2 1 8 1"
      />
      <path
        fill={filled ? "var(--background)" : "var(--accent)"}
        fillOpacity={filled ? 0.25 : undefined}
        stroke={filled ? "none" : "var(--border-hover)"}
        d="M36 1V14Q36 17 39 17H52Z"
      />
      {filled ? (
        <path
          d="M39 30L27 42 14 29 27 16 34 23 27 30"
          fill="none"
          stroke="var(--background)"
          strokeWidth="4"
          pathLength={1}
          className="epub-mark"
        />
      ) : name ? (
        <text
          x="27"
          y="41"
          fill="var(--foreground)"
          fontSize="14"
          fontWeight="600"
          textAnchor="middle"
        >
          {name === "PDF" ? "PDF" : "DOCX"}
        </text>
      ) : null}
    </svg>
  );
}
/* The files lean toward the arrow, then a blank page fills up into the EPUB. */
export function Formats({ staging = false }: { staging?: boolean }) {
  return (
    <div
      className="formats flex items-center justify-center gap-3"
      aria-hidden="true"
    >
      {["DOCX", "PDF", "EPUB"]
        .filter((name) => !staging || name !== "PDF")
        .map((name) => (
          <div className="flex items-center gap-3" key={name}>
            {name === "EPUB" && (
              <ArrowRight
                size={16}
                strokeWidth={1.5}
                className="text-muted-foreground motion-safe:animate-convert-arrow"
              />
            )}
            {name === "EPUB" ? (
              <div className="relative">
                <FileIcon />
                <div className="absolute inset-0 motion-safe:animate-convert-fill motion-safe:[&_.epub-mark]:animate-convert-mark motion-safe:[&_.epub-mark]:[stroke-dasharray:1]">
                  <FileIcon name={name} />
                </div>
              </div>
            ) : (
              <div className="motion-safe:animate-convert-file">
                <FileIcon name={name} />
              </div>
            )}
          </div>
        ))}
    </div>
  );
}
const filePolicy =
  "Files are kept only for processing and deleted immediately afterwards.";
const browse = () => document.getElementById("browse")?.click();
export function Drop({
  caps,
  select,
  retry,
  busy,
}: {
  caps: Caps | null;
  retry: () => void;
  busy: boolean;
  select: (files: FileList) => void;
}) {
  const [active, drag] = useState(false);
  return (
    <div
      className={
        "drop mt-7 flex flex-col items-center rounded-xl border border-dashed px-5 py-8 transition-colors lg:mt-9 lg:py-9 " +
        (active
          ? "border-selected-border bg-selected"
          : "border-input bg-background")
      }
      onDragOver={(e) => {
        e.preventDefault();
        drag(true);
      }}
      onDragLeave={(e) => {
        // Moving over the text inside is not leaving.
        if (!e.currentTarget.contains(e.relatedTarget as Node | null))
          drag(false);
      }}
      onDrop={(e) => {
        e.preventDefault();
        drag(false);
        select(e.dataTransfer.files);
      }}
    >
      {caps && <Formats staging={!caps.inputs.includes("pdf")} />}
      {caps?.siteKey && (
        <p className="text-center font-medium">
          For testing only. Use a made-up sample file. Don’t upload a real
          manuscript.
        </p>
      )}
      <h2 className="mt-4 type-heading">
        {active ? (
          "Drop to Select"
        ) : (
          <>
            <span className="pointer-coarse:hidden">Drop Your File Here</span>
            <span className="hidden pointer-coarse:inline">Choose a File</span>
          </>
        )}
      </h2>
      <Button
        size="lg"
        className="pick mt-5 w-full max-w-60"
        disabled={!caps?.browserToken && !caps?.siteKey}
        onClick={browse}
      >
        <File />
        Select File
      </Button>
      {!caps?.browserToken &&
        !caps?.siteKey &&
        (busy ? (
          <p role="status">Checking available formats…</p>
        ) : (
          <div className="mt-3 text-center">
            <p>Uploads are unavailable right now.</p>
            <Button variant="outline" onClick={retry}>
              Try Again
            </Button>
          </div>
        ))}
      {caps && (
        <>
          <p className="mt-5 text-sm">
            {new Intl.ListFormat("en", { type: "disjunction" }).format(
              caps.inputs.map((i) => i.toUpperCase()),
            )}
            , up to {caps.maxBytes / 1e6} MB
          </p>
          {caps.siteKey && (
            <p className="mt-1 text-center text-sm text-balance text-muted-foreground">
              Complete verification and choose Upload File to send your file.
            </p>
          )}
          <a
            href="#faq-retention"
            className={
              tag +
              " mt-3 max-w-full rounded-lg py-1.5 text-center text-balance transition-colors hover:bg-border-hover pointer-coarse:min-h-11"
            }
          >
            <Clock size={14} className="shrink-0" aria-hidden="true" />
            <span>{filePolicy}</span>
          </a>
        </>
      )}
    </div>
  );
}
/* One design from each of five genres, on a real page. */
const shown = [
  ["fiction-hearth", "Literary"],
  ["romance-love-letter", "Romance"],
  ["fantasy-court", "Fantasy"],
  ["sci-fi-airlock", "Sci-Fi"],
  ["thriller-cold-case", "Thriller"],
];
const designCount = genres.reduce((count, g) => count + g.templates.length, 0);
export function Showcase() {
  const [design, choose] = useState(shown[0][0]);
  return (
    <div
      id="designs"
      className="showcase flex min-w-0 scroll-mt-6 flex-col justify-center bg-stage px-2 pt-8 pb-5"
    >
      <BookPage design={design} className="mx-auto max-w-68 xl:max-w-78" />
      <div
        role="group"
        aria-label="Preview sample designs by genre"
        className="mt-5 flex flex-wrap justify-center gap-x-0.5"
      >
        {shown.map(([id, genre]) => (
          <button
            key={id}
            type="button"
            aria-pressed={id === design}
            className="min-h-8 rounded-md px-1.5 text-sm lg:px-1 xl:px-1.5 text-muted-foreground transition-colors hover:bg-card/70 hover:text-foreground aria-pressed:bg-card aria-pressed:font-medium aria-pressed:text-foreground aria-pressed:shadow-small pointer-coarse:min-h-11"
            onClick={() => choose(id)}
          >
            {genre}
          </button>
        ))}
      </div>
    </div>
  );
}
/* Every section is a cell of the frame, and the thirds line up from one section to the next. */
const cell = "px-4 py-8 sm:px-8 sm:py-10";
const thirds =
  "grid divide-y divide-border md:grid-cols-3 md:divide-x md:divide-y-0";
export function Features() {
  return (
    <div id="features" className={"features scroll-mt-6 " + thirds}>
      <h2 className="sr-only">Features</h2>
      {(
        [
          [
            BookOpen,
            "Preview Your Book",
            "Read the finished EPUB here before you download it.",
          ],
          [
            Palette,
            "Designs for Your Genre",
            `Browse ${designCount} designs across ${genres.length} genres, from romance to poetry.`,
          ],
          [
            ShieldCheck,
            "Checked Before Download",
            "We run EPUBCheck to find file errors before you download your book.",
          ],
        ] as const
      ).map(([Icon, title, description]) => (
        <article key={title} className={cell}>
          <h3 className="flex gap-2 type-label">
            <Icon
              size={18}
              className="mt-[3px] shrink-0 text-muted-foreground"
              aria-hidden="true"
            />
            {title}
          </h3>
          <p className="mt-2 text-muted-foreground">{description}</p>
        </article>
      ))}
    </div>
  );
}
/* The title takes the first third and its content the other two. */
const block =
  "grid scroll-mt-6 divide-y divide-border md:grid-cols-3 md:divide-x md:divide-y-0";
const title = "type-title";
export function Details({ caps }: { caps: Caps }) {
  const [answer, setAnswer] = useState("");

  // The targets mount after capabilities load, including on a direct visit.
  useEffect(() => {
    function followLink() {
      const id = location.hash.slice(1);
      if (!id) return;
      const target = document.getElementById(id);
      if (!target) return;
      if (id.startsWith("faq-")) {
        setAnswer(id);
        target.querySelector("button")?.focus({ preventScroll: true });
        target.scrollIntoView({ block: "center" });
      } else {
        target.scrollIntoView();
      }
    }
    followLink();
    window.addEventListener("hashchange", followLink);
    return () => window.removeEventListener("hashchange", followLink);
  }, []);

  return (
    <>
      <section id="formats" className={block}>
        <h2 className={"px-4 py-8 sm:px-8 md:py-6 " + title}>
          Supported Formats
        </h2>
        <dl className="divide-y divide-border md:col-span-2">
          {[
            [
              "word",
              !caps?.inputs.includes("doc") ? "DOCX" : "DOC & DOCX",
              "We look for chapters even if you didn’t use heading styles. Review the headings we find before converting.",
            ],
            [
              "pdf",
              "PDF",
              "For text-heavy PDFs, try flowing text that readers can resize. For illustrated books, keep the page layout. Check scanned text for mistakes.",
            ],
            [
              "epub",
              "EPUB",
              "Check an EPUB and fix supported errors. If a new design is available, you can preview it first.",
            ],
          ]
            .filter(([id]) => id !== "pdf" || caps.inputs.includes("pdf"))
            .map(([id, term, desc]) => (
              <div
                id={id}
                key={id}
                className="grid scroll-mt-6 gap-1 px-4 py-6 sm:grid-cols-[9.5rem_1fr] sm:gap-4 sm:px-8 md:py-8"
              >
                <dt className="flex h-6 items-center gap-3 type-label max-sm:mb-2">
                  <FileIcon name={term} width={28} />
                  {term}
                </dt>
                <dd className="text-muted-foreground">{desc}</dd>
              </div>
            ))}
        </dl>
      </section>
      <HowItWorks caps={caps} title={title} />
      <AuthorReviews />
      <section id="faq" className={block}>
        <h2 className={cell + " " + title}>Frequently Asked Questions</h2>
        <Accordion
          type="single"
          collapsible
          value={answer}
          onValueChange={(value) => {
            setAnswer(value);
            // A closed answer must be reachable again from the same link.
            if (location.hash.startsWith("#faq-")) {
              history.replaceState(
                history.state,
                "",
                location.pathname + location.search,
              );
            }
          }}
          className="px-1 py-4 sm:px-5 sm:py-6 md:col-span-2"
        >
          {[
            [
              "faq-retention",
              "How Long Do You Keep My Files?",
              filePolicy +
                ` We send the finished EPUB to this tab and delete the server copy. Save it before closing or reloading. If the transfer never starts, the result expires in one minute. Drafts expire after ${caps.draftIdleSeconds / 60} minutes of inactivity. Start Over removes a draft sooner.`,
            ],
            ...(caps?.inputs.includes("pdf")
              ? [
                  [
                    "faq-resize",
                    "Should Readers Be Able to Resize the Text?",
                    "For novels and other text-heavy books, choose flowing text. It adjusts to the screen. For comics and picture books, fixed pages keep words and pictures together.",
                  ],
                  [
                    "faq-layout",
                    "Will My Pages Look the Same?",
                    "Flowing text changes line and page breaks as readers adjust the font size. Fixed layout keeps your PDF pages in place. Manupub automatically keeps selectable text where possible and uses page images for complex designs.",
                  ],
                ]
              : []),
            [
              "faq-locked",
              "Can I Use a Locked File?",
              "Use an unlocked copy you have permission to convert. We can’t change protected EPUBs." +
                (caps?.inputs.includes("pdf")
                  ? " We can’t open password-protected PDFs."
                  : ""),
            ],
            [
              "faq-text",
              "Will You Rewrite My Book?",
              "We format your text without rewriting your prose. Review any changes we flag, especially tracked edits and pictures." +
                (caps?.inputs.includes("pdf")
                  ? " Check scanned text against the original."
                  : ""),
            ],
            [
              "faq-validation",
              "What Does EPUBCheck Do?",
              "It checks the structure of your EPUB for technical errors. Review the words, pictures and layout in the preview before you publish.",
            ],
            [
              "faq-templates",
              "Can I Change the Template After Conversion?",
              "Save your EPUB first. Choose Change the Template to upload the original again from this tab. If that option isn’t available, select your file again to start a new conversion.",
            ],
          ].map(([id, q, a]) => (
            <AccordionItem key={id} id={id} value={id}>
              <AccordionTrigger>{q}</AccordionTrigger>
              <AccordionContent>{a}</AccordionContent>
            </AccordionItem>
          ))}
        </Accordion>
      </section>
      <section
        className={
          "flex flex-col gap-6 sm:flex-row sm:items-center sm:justify-between " +
          cell
        }
      >
        <h2 className={title}>Ready to Make Your eBook?</h2>
        <Button
          size="lg"
          className="shrink-0"
          disabled={!caps.browserToken && !caps.siteKey}
          onClick={browse}
        >
          <File />
          Select File
        </Button>
      </section>
    </>
  );
}
