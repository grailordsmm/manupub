"use client";
import { useEffect, useRef } from "react";
import { Check, Download } from "lucide-react";
import { Button } from "@/components/ui/button";
import { Confirm } from "@/components/confirm";
import { Notice } from "@/components/notice";
import { Frame } from "@/components/frame";
import { SiteHeader } from "@/components/site";
import { SiteFooter } from "@/components/site-footer";
import { Details, Drop, Features, Showcase } from "./landing";
import { PublishingLogos } from "./publishing-logos";
import { Steps } from "./steps";
import { useBook } from "./useBook";
const steps = ["Upload", "Format", "Details", "Convert", "Download"];
function Stepper({
  step,
  open,
}: {
  step: number;
  /* Reopens an earlier step. Missing while there is nothing to reopen. */
  open?: (step: number) => void;
}) {
  return (
    <div>
      <div className="mobile-step p-4 sm:hidden" aria-hidden="true">
        <div className="flex gap-1.5">
          {steps.map((label, i) => (
            <span
              key={label}
              className={
                "h-0.5 flex-1 " + (i < step ? "bg-primary" : "bg-border-hover")
              }
            />
          ))}
        </div>
        <div className="mt-3 flex justify-between text-sm font-medium">
          {steps[step - 1]}
          <span className="font-normal text-muted-foreground tabular-nums">
            Step {step} of {steps.length}
          </span>
        </div>
      </div>
      <ol
        className="grid grid-cols-5 divide-x divide-border max-sm:sr-only"
        aria-label="Conversion steps"
      >
        {steps.map((label, i) => {
          const current = i === step - 1;
          const done = i < step - 1;
          // The upload is over, and a conversion starts from Configure.
          const reopen = done && open && (i === 1 || i === 2);
          return (
            <li
              key={label}
              aria-current={current ? "step" : undefined}
              className={
                "relative flex h-14 min-w-0 items-center gap-2 px-3 text-sm transition-colors md:gap-3 md:px-4 lg:px-6 " +
                (current
                  ? "bg-card font-medium before:absolute before:inset-x-0 before:-bottom-px before:h-0.5 before:bg-primary"
                  : "text-muted-foreground") +
                (reopen ? " hover:bg-accent" : "")
              }
            >
              <span
                aria-hidden="true"
                className="font-normal text-ordinal tabular-nums max-md:hidden"
              >
                0{i + 1}
              </span>
              {reopen ? (
                <button
                  type="button"
                  className="before:absolute before:inset-0 hover:text-foreground"
                  onClick={() => open(i + 1)}
                >
                  {label}
                </button>
              ) : (
                label
              )}
              {done && (
                <Check
                  className="ml-auto size-4 shrink-0"
                  aria-label="Completed"
                />
              )}
            </li>
          );
        })}
      </ol>
    </div>
  );
}
export default function Home() {
  const w = useBook();
  const main = useRef<HTMLElement>(null);
  const started = !!w.file || !!w.job;
  const available = !!(w.caps?.siteKey || w.caps?.browserToken);
  const missing = !started && w.gone;
  const inDialog = w.question?.offerDownload;
  const error =
    w.error ||
    (missing
      ? "We can’t reopen this book in this browser. Select your file to start again."
      : "");
  // Cover the whole document, including dialogs rendered outside the main panel.
  useEffect(() => {
    const root = document.documentElement;
    const pointer = () => root.setAttribute("data-pointer", "");
    const keyboard = () => root.removeAttribute("data-pointer");
    window.addEventListener("pointerdown", pointer, true);
    window.addEventListener("keydown", keyboard, true);
    return () => {
      window.removeEventListener("pointerdown", pointer, true);
      window.removeEventListener("keydown", keyboard, true);
      keyboard();
    };
  }, []);
  // A file that misses the drop area must not replace the page.
  useEffect(() => {
    const block = (e: DragEvent) => {
      if (e.dataTransfer?.types.includes("Files")) e.preventDefault();
    };
    window.addEventListener("dragover", block);
    window.addEventListener("drop", block);
    return () => {
      window.removeEventListener("dragover", block);
      window.removeEventListener("drop", block);
    };
  }, []);
  useEffect(() => {
    if (started || w.gone) {
      // Starting over should return to the picker, not a previous section link.
      if (location.hash) {
        history.replaceState(
          history.state,
          "",
          location.pathname + location.search,
        );
      }
      main.current?.querySelector("h1")?.focus({ preventScroll: true });
      window.scrollTo({ top: 0, behavior: "instant" });
    } else if (available && !location.hash) {
      main.current
        ?.querySelector<HTMLButtonElement>(".pick")
        ?.focus({ preventScroll: true });
    }
  }, [
    w.step,
    started,
    w.gone,
    w.info,
    w.job?.state === "cancelled",
    w.job?.state === "failed",
  ]);
  return (
    <div>
      <SiteHeader home />
      <main
        ref={main}
        className={
          "mx-auto w-full px-4 pb-12 sm:px-6 " +
          (started ? "max-w-[1080px]" : "max-w-[1128px]")
        }
      >
        <input
          type="file"
          hidden
          id="browse"
          accept={w.caps?.inputs.map((f) => "." + f).join(",")}
          onChange={(e) => {
            if (e.target.files?.length) w.select(e.target.files);
            e.target.value = "";
          }}
        />
        {!started ? (
          <Frame className="sm:mt-[45px]">
            <section className="hero grid divide-y divide-border md:grid-cols-[1fr_21rem] md:divide-x md:divide-y-0 lg:grid-cols-3">
              <div className="min-w-0 px-4 py-8 sm:px-8 sm:py-10 lg:col-span-2 lg:py-14">
                <h1 tabIndex={-1} className="type-display">
                  Turn Your Manuscript Into an eBook
                </h1>
                <p className="mt-4 max-w-[34rem] type-lead text-muted-foreground lg:mt-5">
                  {!w.caps
                    ? "Preview your book and download a checked EPUB."
                    : w.caps.siteKey
                      ? "Convert a sample DOCX file to EPUB or check a sample EPUB."
                      : w.caps.inputs.includes("pdf")
                        ? "Convert a Word file or PDF to EPUB, or check an existing EPUB."
                        : "Convert a Word file to EPUB or check an existing EPUB."}
                </p>
                <Drop
                  retry={w.retryConnection}
                  busy={w.busy}
                  caps={w.caps}
                  select={w.select}
                />
              </div>
              <Showcase />
            </section>
            {w.caps && (
              <>
                <PublishingLogos />
                <Features />
                <Details caps={w.caps} />
              </>
            )}
          </Frame>
        ) : (
          <>
            <div className="sr-only" aria-live="polite">
              Step {w.step} of {steps.length}. {steps[w.step - 1]}
            </div>
            <Frame className="sm:mt-8">
              <Stepper
                step={w.step}
                open={
                  w.info &&
                  w.settings &&
                  !w.busy &&
                  w.job?.state === "awaiting_configuration"
                    ? w.go
                    : undefined
                }
              />
              <Steps w={w} />
            </Frame>
          </>
        )}
        <Notice
          error
          raised={started && (w.step === 2 || w.step === 3)}
          text={inDialog ? "" : error}
          onClose={() => {
            w.dismiss();
            if (!started)
              main.current?.querySelector<HTMLButtonElement>(".pick")?.focus();
          }}
        >
          {w.job && !w.info && (
            <Button
              variant="outline"
              size="sm"
              className="shrink-0"
              onClick={() => location.reload()}
            >
              Reload Page
            </Button>
          )}
        </Notice>
        {!error && (
          <Notice
            raised={started && (w.step === 2 || w.step === 3)}
            text={inDialog ? "" : w.notice}
            onClose={() => w.setNotice("")}
          />
        )}
        <Confirm question={w.question} busy={w.busy}>
          <Button
            type="button"
            variant="outline"
            size="sm"
            className="mt-2 justify-self-start"
            disabled={w.busy}
            onClick={w.download}
          >
            <Download />
            Download Current EPUB
          </Button>
          {error ? (
            <p role="alert" className="text-sm text-destructive">
              {error}
            </p>
          ) : (
            <p role="status" className="text-sm wrap-anywhere empty:hidden">
              {inDialog && w.busy ? "Requesting download…" : w.notice}
            </p>
          )}
        </Confirm>
      </main>
      {(started || w.caps) && <SiteFooter home newTab={started} />}
    </div>
  );
}
