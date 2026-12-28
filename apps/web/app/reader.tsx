import { useEffect, useLayoutEffect, useRef, useState } from "react";
import {
  ChevronLeft,
  ChevronRight,
  Maximize,
  Minimize,
  Minus,
  Plus,
} from "lucide-react";
import { Button } from "@/components/ui/button";
import { Alert, AlertDescription } from "@/components/ui/alert";
import {
  NativeSelect,
  NativeSelectOption,
} from "@/components/ui/native-select";
import { Spinner } from "@/components/ui/spinner";

/* What Configure decides about a draft, as the reader frame receives it. */
export type Edition = {
  chapters?: Record<string, boolean>;
  names?: Record<string, string>;
  template?: boolean;
  existing?: import("./api").Analysis["existingPages"];
  title: string;
  author: string;
  publisher: string;
  pageText: Record<string, import("./api").PageBody>;
  pages: string[];
  offered: string[];
  cover?: string;
  rules?: string;
  show?: string;
};

/* The page is laid out at one size and then scaled, so zooming never moves a
   word to another page. */
const sheet = { width: 450, height: 600, margin: 24 };
const zooms = [0.5, 0.75, 1, 1.25, 1.5, 2, 2.5, 3];

/* Shows one rendition in the isolated reader. The list above picks the
   section, the bar below turns pages and zooms. */
export function Reader({
  path,
  preview,
  failure,
  fixed = false,
  start = 0,
  design,
  edition,
}: {
  path?: string;
  preview?: string;
  failure: string;
  fixed?: boolean;
  start?: number | "chapter";
  /* Restyles the open book in place when the rendition holds several designs. */
  design?: string;
  /* Applies the visitor's details to a draft. Send a new object to update it. */
  edition?: Edition;
}) {
  const [labels, setLabels] = useState<string[]>([]),
    [index, setIndex] = useState(0),
    [place, setPlace] = useState({ page: 0, pages: 0 }),
    // Width over height of the cover while it is the open page.
    [cover, setCover] = useState<number>(),
    [error, setError] = useState(""),
    [updating, setUpdating] = useState(false),
    [attempt, retry] = useState(0),
    [ready, setReady] = useState(false);
  const root = useRef<HTMLDivElement>(null),
    stage = useRef<HTMLDivElement>(null);
  const [room, setRoom] = useState({ width: 0, height: 0 }),
    // A share of the size at which the whole page shows, or the full width.
    [zoom, setZoom] = useState<number | "width">(1),
    [full, setFull] = useState(false),
    [canFill, setCanFill] = useState(false);
  useLayoutEffect(() => {
    const el = stage.current!;
    const measure = () =>
      setRoom({ width: el.clientWidth, height: el.clientHeight });
    measure();
    const watch = new ResizeObserver(measure);
    watch.observe(el);
    // iPhones have no full screen for a page.
    setCanFill(document.fullscreenEnabled);
    const changed = () => setFull(document.fullscreenElement === root.current);
    document.addEventListener("fullscreenchange", changed);
    return () => {
      watch.disconnect();
      document.removeEventListener("fullscreenchange", changed);
    };
  }, []);
  const frame = useRef<HTMLIFrameElement>(null);
  const revision = useRef(0);
  // Read when the book opens, so a choice made before then still counts.
  const opening = useRef({ start, failure, design, edition, sent: false });
  opening.current.design = design;
  opening.current.edition = edition;
  const send = (message: object) =>
    frame.current?.contentWindow?.postMessage(message, "*");
  useEffect(() => {
    if (!ready) return;
    function message(e: MessageEvent) {
      if (e.source === frame.current?.contentWindow) {
        if (e.data.revision === revision.current) setUpdating(false);
        if (e.data.labels) setLabels(e.data.labels);
        if (e.data.pages) {
          setIndex(e.data.index);
          setPlace({ page: e.data.page, pages: e.data.pages });
          setCover(e.data.cover);
        }
        if (
          e.data.failed &&
          (!e.data.revision || e.data.revision === revision.current)
        )
          setError(opening.current.failure);
      }
    }
    window.addEventListener("message", message);
    opening.current.sent = false;
    setUpdating(false);
    setPlace({ page: 0, pages: 0 });
    setLabels([]);
    setCover(undefined);
    setError("");
    const abort = new AbortController();
    const load = path
      ? fetch(path, { signal: abort.signal }).then((r) => {
          if (!r.ok) throw Error();
          return r.text();
        })
      : Promise.resolve(preview || "");
    load
      .then((html) => {
        if (abort.signal.aborted) return;
        if (!html.trim()) throw Error();
        send({
          html,
          start: opening.current.start,
          design: opening.current.design,
          edition: opening.current.edition,
        });
        opening.current.sent = true;
      })
      .catch(() => {
        if (!abort.signal.aborted) setError(opening.current.failure);
      });
    return () => {
      abort.abort();
      window.removeEventListener("message", message);
    };
  }, [ready, path, preview, attempt]);
  function update(changes: object) {
    if (!opening.current.sent) return;
    setUpdating(true);
    send({ ...changes, revision: ++revision.current });
  }
  useEffect(() => {
    if (design) update({ design });
  }, [design]);
  useEffect(() => {
    if (edition) update({ edition });
  }, [edition]);
  const loading = !place.pages && !error;
  const last = index === labels.length - 1 && place.page === place.pages - 1;
  const { width } = sheet;
  const across = Math.max(0, room.width - 2 * sheet.margin) / width;
  const whole = Math.min(
    across,
    Math.max(0, room.height - 2 * sheet.margin) / sheet.height,
  );
  // The full width leaves a little room for the scrollbar.
  const scale =
    zoom === "width"
      ? Math.max(whole, across - (across > whole ? 12 / width : 0))
      : whole * zoom;
  // A cover is centred on the page. Trim the sheet to it, so no paper shows.
  const shape = fixed ? undefined : cover;
  const paper = { width: width * scale, height: sheet.height * scale };
  const visible = shape
    ? {
        width: Math.floor(Math.min(paper.width, paper.height * shape)),
        height: Math.floor(Math.min(paper.height, paper.width / shape)),
      }
    : paper;
  const percent = whole ? scale / whole : 1;
  const smaller = zooms.findLast((z) => z < percent - 0.01),
    larger = zooms.find((z) => z > percent + 0.01);
  return (
    <div
      ref={root}
      className="reader @container flex h-full min-w-0 flex-col bg-stage"
    >
      <div className="px-4 pt-4">
        <div className="mx-auto max-w-[350px]">
          <p
            role="status"
            className="mb-2 flex h-4 items-center justify-center gap-2 text-[11px] tracking-widest text-muted-foreground uppercase"
          >
            {loading ? (
              <Spinner aria-hidden="true" role={undefined} className="size-3" />
            ) : (
              <span
                aria-hidden="true"
                className={`size-1.5 rounded-full ${error ? "bg-destructive" : updating ? "bg-muted-foreground" : "bg-success"}`}
              />
            )}
            {error
              ? "Preview Unavailable"
              : loading
                ? "Opening Preview"
                : updating
                  ? "Updating Preview"
                  : "Live Book Preview"}
          </p>
          <NativeSelect
            className="rounded-lg shadow-xs"
            aria-label="Table of contents"
            value={index}
            disabled={!labels.length || !!error}
            onChange={(e) => {
              const i = Number(e.target.value);
              setIndex(i);
              opening.current.start = i;
              if (opening.current.sent) send({ index: i });
            }}
          >
            {!labels.length && (
              <NativeSelectOption value={0}>Contents</NativeSelectOption>
            )}
            {labels.map((label, i) => (
              <NativeSelectOption key={i} value={i}>
                {label}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </div>
      </div>
      <div
        ref={stage}
        className="relative min-h-0 flex-1 max-md:aspect-[10/13] max-md:flex-none"
      >
        <div className="absolute inset-0 flex overflow-auto [scrollbar-width:thin]">
          {/* Auto margins centre the page and still let all of it scroll. */}
          <div className="m-auto p-6">
            <div
              className="relative overflow-hidden rounded-[2px] bg-background shadow-paper"
              style={visible}
            >
              <iframe
                title="eBook preview"
                ref={frame}
                onLoad={() => setReady(true)}
                sandbox="allow-scripts"
                src="/reader.html"
                className="absolute block max-w-none origin-top-left"
                style={{
                  left: (visible.width - paper.width) / 2,
                  top: (visible.height - paper.height) / 2,
                  width,
                  height: sheet.height,
                  transform: `scale(${scale})`,
                }}
              />
              {error && (
                <div className="absolute inset-0 z-1 flex items-center justify-center bg-background p-6 text-sm text-muted-foreground">
                  <Alert variant="destructive">
                    <AlertDescription>
                      {error}
                      {(path || preview) && (
                        <Button
                          type="button"
                          variant="outline"
                          onClick={() => {
                            setError("");
                            retry((i) => i + 1);
                          }}
                        >
                          Retry Preview
                        </Button>
                      )}
                    </AlertDescription>
                  </Alert>
                </div>
              )}
            </div>
          </div>
        </div>
      </div>
      <div className="flex min-h-16 shrink-0 items-center justify-center px-2 pb-2 @max-[20rem]:px-1">
        <div
          role="group"
          aria-label="Preview controls"
          className="pager flex flex-wrap items-center justify-center rounded-xl bg-background p-1 text-sm shadow-small [&_button]:text-foreground [&_button:disabled]:text-disabled-foreground"
        >
          <div className="flex items-center">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              title="Previous Page"
              aria-label="Previous page"
              disabled={!place.pages || (!index && !place.page)}
              onClick={() => send({ turn: -1 })}
            >
              <ChevronLeft />
            </Button>
            <span
              aria-hidden="true"
              className="min-w-12 text-center font-mono text-[13px] @max-[20rem]:min-w-8"
            >
              {place.pages > 0 &&
                (fixed
                  ? `${index + 1}/${labels.length}`
                  : `${place.page + 1}/${place.pages}`)}
            </span>
            <span role="status" className="sr-only">
              {place.pages > 0 &&
                (fixed
                  ? `Page ${index + 1} of ${labels.length}`
                  : `Page ${place.page + 1} of ${place.pages} in this section`)}
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              title="Next Page"
              aria-label="Next page"
              disabled={!place.pages || last}
              onClick={() => send({ turn: 1 })}
            >
              <ChevronRight />
            </Button>
          </div>
          <div className="flex items-center before:mx-1 @max-[20rem]:before:mx-0 before:h-5 before:w-px before:bg-border">
            <Button
              type="button"
              variant="ghost"
              size="icon"
              title="Zoom Out"
              aria-label="Zoom out"
              disabled={!smaller}
              onClick={() => smaller && setZoom(smaller)}
            >
              <Minus />
            </Button>
            <span className="w-12 text-center font-mono text-[13px] @max-[25rem]:hidden">
              {Math.round(percent * 100)}%
            </span>
            <Button
              type="button"
              variant="ghost"
              size="icon"
              title="Zoom In"
              aria-label="Zoom in"
              disabled={!larger}
              onClick={() => larger && setZoom(larger)}
            >
              <Plus />
            </Button>
          </div>
          <div
            className={`flex items-center before:mx-1 @max-[20rem]:before:mx-0 before:h-5 before:w-px before:bg-border ${canFill ? "" : "@max-[28rem]:hidden"}`}
          >
            {/* Its name says what it does next, so it needs no pressed state. */}
            <Button
              type="button"
              variant="ghost"
              size="sm"
              className="w-20 px-0 @max-[28rem]:hidden"
              onClick={() => setZoom(zoom === "width" ? 1 : "width")}
            >
              {zoom === "width" ? "Fit Page" : "Fit Width"}
            </Button>
            {canFill && (
              <Button
                type="button"
                variant="ghost"
                size="icon"
                aria-label={full ? "Exit full screen" : "Full screen"}
                title={full ? "Exit Full Screen" : "Full Screen"}
                onClick={() =>
                  (full
                    ? document.exitFullscreen()
                    : root.current!.requestFullscreen()
                  ).catch(() => undefined)
                }
              >
                {full ? <Minimize /> : <Maximize />}
              </Button>
            )}
          </div>
        </div>
      </div>
    </div>
  );
}
