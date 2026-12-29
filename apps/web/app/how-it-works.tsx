import { Check, File } from "lucide-react";
import {
  useEffect,
  useRef,
  useState,
  type KeyboardEvent,
  type ReactNode,
} from "react";
import { cn } from "cn";
import { BookPage } from "@/components/book-page";
import { Stages } from "@/components/stages";
import { converting, labels, stages, type Caps } from "./api";

/* The drawing, in pixels. A sheet is a square laid flat by the matrix, which
   puts its first corner on the left and lifts its top edge to the right. */
const side = 168;
const flat = "matrix(0.9, -0.32, 0.72, 0.43, 0, 0)";
const width = 272;
const first = 92;
const gap = 56;
/* The sheets above the current one rise to uncover it. */
const lift = 28;
const height = first + 4 * gap + 80;
const pause = 4000;

const still = () => matchMedia("(prefers-reduced-motion: reduce)").matches;

/* A made-up book shows what each step looks like. */
const book = "The Silent River";

function Example({ type, children }: { type: string; children: ReactNode }) {
  return (
    <div
      aria-hidden="true"
      className="mt-6 flex min-h-76 flex-col rounded-lg border bg-card p-4 text-sm sm:p-5"
    >
      <p className="mb-4 flex items-center gap-2 font-medium">
        <File size={16} className="shrink-0 text-muted-foreground" />
        <span className="min-w-0 truncate">
          {book}.{type.toLowerCase()}
        </span>
        <span className="ml-auto font-normal text-muted-foreground">
          {type}
        </span>
      </p>
      {children}
    </div>
  );
}

function Found() {
  return (
    <ul className="grid gap-2">
      {[
        ["Title Page", "1"],
        ["Dedication", "1"],
        ["Chapters", "24"],
        ["Pictures", "3"],
        ["Footnotes", "12"],
      ].map(([name, count]) => (
        <li
          key={name}
          className="flex items-center gap-2 rounded-md border border-dashed border-input px-3 py-2"
        >
          <Check size={16} className="text-success" />
          {name}
          <span className="ml-auto text-muted-foreground tabular-nums">
            {count}
          </span>
        </li>
      ))}
    </ul>
  );
}

function Formats({ pdf }: { pdf: boolean }) {
  return (
    <ul className="divide-y divide-border border-y">
      {[
        "apply_template",
        "preserve_formatting",
        ...(pdf ? ["preserve_layout"] : []),
      ].map((id, i) => (
        <li
          key={id}
          className={cn(
            "relative flex items-center gap-2.5 px-3 py-4 font-medium",
            i === 0 &&
              "before:absolute before:inset-y-0 before:left-0 before:w-0.5 before:bg-primary",
          )}
        >
          <span
            className={cn(
              "size-4 rounded-full border border-input",
              i === 0 && "border-5 border-primary",
            )}
          />
          {labels[id]}
        </li>
      ))}
    </ul>
  );
}

function BookDetails() {
  return (
    <>
      <dl className="grid gap-3 sm:grid-cols-2">
        {[
          ["Title", book],
          ["Author", "Anna Reed"],
        ].map(([label, value]) => (
          <div key={label}>
            <dt className="font-medium">{label}</dt>
            <dd className="mt-1.5 rounded-md border px-3 py-2">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-4 font-medium">Chapters and Sections</p>
      <ul className="mt-1.5 divide-y divide-border border-y">
        {["The Crossing", "Low Water", "What the Ferryman Knew"].map((name) => (
          <li key={name} className="flex items-center gap-2.5 py-2">
            <span className="grid size-4 place-items-center rounded-sm bg-primary text-primary-foreground">
              <Check size={12} strokeWidth={3} />
            </span>
            {name}
          </li>
        ))}
      </ul>
    </>
  );
}

/* Ticks the stages off while the step is shown. */
function Converting({ shown }: { shown: boolean }) {
  const [at, setAt] = useState(2);
  useEffect(() => {
    if (!shown || still()) return;
    setAt(0);
    const timer = window.setInterval(
      () => setAt((n) => Math.min(n + 1, converting.length)),
      800,
    );
    return () => window.clearInterval(timer);
  }, [shown]);
  return (
    <div className="[--pad:0rem]">
      <Stages names={converting.map((s) => stages[s])} at={at} />
    </div>
  );
}

function Finished() {
  return (
    <div className="flex flex-1 items-center gap-5 rounded-md bg-stage p-5 sm:gap-8 sm:px-8">
      <BookPage design="fiction-hearth" className="w-32 shrink-0 sm:w-40" />
      <ul className="grid gap-3">
        {["EPUBCheck Passed", "24 Chapters", "Ready to Download"].map(
          (fact) => (
            <li key={fact} className="flex gap-2">
              <Check size={16} className="mt-0.5 shrink-0 text-success" />
              {fact}
            </li>
          ),
        )}
      </ul>
    </div>
  );
}

export function HowItWorks({ caps, title }: { caps: Caps; title: string }) {
  const [at, setAt] = useState(0);
  // Moving on would pull the keyboard focus away from its step.
  const [focused, setFocused] = useState(false);
  const [visible, setVisible] = useState(false);
  const section = useRef<HTMLElement>(null);
  const tabs = useRef<(HTMLButtonElement | null)[]>([]);
  const pdf = caps.inputs.includes("pdf");
  const word = caps.inputs.includes("doc") ? "DOC, DOCX" : "DOCX";

  const steps: {
    name: string;
    title: string;
    text: string;
    example: ReactNode;
  }[] = [
    {
      name: "Upload",
      title: "Upload Your File",
      text: `Choose a ${word}${pdf ? ", PDF" : ""} or EPUB file. We read it and look for its chapters, pictures and notes.`,
      example: (
        <Example type="DOCX">
          <Found />
        </Example>
      ),
    },
    {
      name: "Format",
      title: "Choose a Format",
      text: "Apply one of our designs or keep your own formatting. We show the choices that suit your file.",
      example: (
        <Example type="DOCX">
          <Formats pdf={pdf} />
        </Example>
      ),
    },
    {
      name: "Details",
      title: "Review Your Details",
      text: "Check the title, author and chapters. You can also add a cover and choose fonts.",
      example: (
        <Example type="DOCX">
          <BookDetails />
        </Example>
      ),
    },
    {
      name: "Convert",
      title: "Let Us Build Your eBook",
      text: "Follow each stage as we create the EPUB and check it for errors.",
      example: (
        <Example type="DOCX">
          <Converting shown={at === 3} />
        </Example>
      ),
    },
    {
      name: "Download",
      title: "Preview and Download",
      text: "Read the finished book here, then save your EPUB.",
      example: (
        <Example type="EPUB">
          <Finished />
        </Example>
      ),
    },
  ];

  useEffect(() => {
    // The section counts as in view once it reaches the middle of the window.
    const watch = new IntersectionObserver(
      ([entry]) => setVisible(entry.isIntersecting),
      { rootMargin: "-35% 0px" },
    );
    watch.observe(section.current!);
    return () => watch.disconnect();
  }, []);
  useEffect(() => {
    // The steps keep advancing, also after a click.
    if (focused || !visible || still()) return;
    const timer = window.setTimeout(
      () => setAt((at + 1) % steps.length),
      pause,
    );
    return () => window.clearTimeout(timer);
  }, [at, focused, visible, steps.length]);

  function move(event: KeyboardEvent) {
    const last = steps.length - 1;
    const next = {
      ArrowDown: at === last ? 0 : at + 1,
      ArrowRight: at === last ? 0 : at + 1,
      ArrowUp: at === 0 ? last : at - 1,
      ArrowLeft: at === 0 ? last : at - 1,
      Home: 0,
      End: last,
    }[event.key];
    if (next === undefined) return;
    event.preventDefault();
    setAt(next);
    tabs.current[next]?.focus();
  }
  const top = (i: number) => first + i * gap - (i < at ? lift : 0);
  const moving =
    "transition-[transform,background-color,border-color,box-shadow,color] duration-500 ease-in-out motion-reduce:transition-none";

  return (
    <section
      id="how-it-works"
      ref={section}
      aria-labelledby="how-it-works-title"
      className="grid scroll-mt-6 divide-y divide-border md:grid-cols-[19rem_1fr] md:divide-x md:divide-y-0 lg:grid-cols-3"
    >
      <div className="flex min-w-0 flex-col bg-stage">
        <h2
          id="how-it-works-title"
          className={cn("px-4 pt-8 sm:px-8 sm:pt-10", title)}
        >
          How It Works
        </h2>
        <div className="grid flex-1 place-items-center pb-8">
          <div
            role="tablist"
            aria-labelledby="how-it-works-title"
            aria-orientation="vertical"
            className="relative isolate"
            style={{ width, height }}
            onKeyDown={move}
            onFocus={(e) => setFocused(e.target.matches(":focus-visible"))}
            onBlur={() => setFocused(false)}
          >
            {/* Guides through the rounded outer corners hold the stack together. */}
            {[
              [5, 0],
              [width - 6, 18],
            ].map(([left, drop]) => (
              <span
                key={left}
                aria-hidden="true"
                className="absolute border-l border-dashed border-border-hover"
                style={{ left, top: first + drop, height: 4 * gap }}
              />
            ))}
            {steps.map(({ name }, i) => (
              <button
                key={name}
                ref={(node) => {
                  tabs.current[i] = node;
                }}
                type="button"
                role="tab"
                id={"step-" + i}
                aria-controls={"step-panel-" + i}
                aria-selected={i === at}
                tabIndex={i === at ? 0 : -1}
                className={cn(
                  "group absolute top-0 left-0 flex origin-top-left flex-col overflow-hidden rounded-xl border p-3.5 text-left",
                  i === at
                    ? "border-foreground bg-card text-foreground shadow-[0_0_22px_#00000026]"
                    : "border-border-hover/70 text-muted-foreground/80 hover:text-foreground",
                  // Passed sheets are the clearest.
                  i < at && "bg-card/25",
                  i > at && "bg-card/55",
                  moving,
                )}
                style={{
                  width: side,
                  height: side,
                  zIndex: steps.length - i,
                  transform: `translateY(${top(i)}px) ${flat}`,
                }}
                onClick={() => setAt(i)}
              >
                <span aria-hidden="true" className="grid gap-1.5">
                  {[88, 70, 80, 58].map((line) => (
                    <span
                      key={line}
                      className="h-[3px] rounded-full bg-border-hover/50 group-aria-selected:bg-input"
                      style={{ width: line }}
                    />
                  ))}
                </span>
                <span
                  aria-hidden="true"
                  className="mt-auto type-heading-lg text-ordinal/70 tabular-nums group-aria-selected:text-foreground"
                >
                  {i + 1}
                </span>
                <span className="text-base font-medium">{name}</span>
                {/* A band reads down the current sheet, once per step. */}
                {i === at && (
                  <span
                    aria-hidden="true"
                    className="pointer-events-none absolute inset-x-0 top-0 h-10 animate-scan border-b border-foreground/25 bg-linear-to-b from-transparent to-foreground/15 motion-reduce:hidden"
                  />
                )}
              </button>
            ))}
          </div>
        </div>
      </div>
      {/* The panels share one cell, so the height never changes. */}
      <div className="grid min-w-0 bg-card px-4 py-8 sm:px-8 sm:py-10 lg:col-span-2">
        {steps.map(({ name, title, text, example }, i) => (
          <div
            key={name}
            role="tabpanel"
            id={"step-panel-" + i}
            aria-labelledby={"step-" + i}
            className={cn(
              "col-start-1 row-start-1 min-w-0 transition-opacity duration-300 motion-reduce:transition-none",
              i !== at && "invisible opacity-0",
            )}
          >
            <h3 className="type-heading">{title}</h3>
            <p className="mt-1 text-muted-foreground">{text}</p>
            {example}
          </div>
        ))}
      </div>
    </section>
  );
}
