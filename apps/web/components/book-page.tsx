import { useEffect, useState } from "react";
import { cn } from "cn";

const sheet =
  "paper relative aspect-3/4 w-full overflow-hidden rounded-[2px] bg-background shadow-paper";
const escape = (text: string) =>
  text.replace(/[&<>"]/g, (c) => `&#${c.charCodeAt(0)};`);
/* The page fills the frame and its text grows with it. The column ends the
   page on a whole line, and the rest of the sample falls outside. */
const layout = `
html{height:100%;overflow:hidden}
body{box-sizing:border-box;width:100vw;max-width:none;height:100vh;margin:0;padding:10vw 11vw;overflow:hidden;font-size:4.3vw;columns:78vw;column-gap:22vw;column-fill:auto}
section:not(.shown){display:none}
.shown>:first-child{margin-top:12vw}`;

/* One page of a design, from the samples the engine makes. With a title it
   is that book's title page, otherwise the first chapter of the sample. */
export function BookPage({
  design,
  title,
  author,
  className,
}: {
  design: string;
  title?: string | null;
  author?: string | null;
  className?: string;
}) {
  const [source, setSource] = useState("");
  useEffect(() => {
    const stop = new AbortController();
    fetch(`/samples/${encodeURIComponent(design)}.html`, {
      signal: stop.signal,
    })
      .then((r) => (r.ok ? r.text() : ""))
      .then(setSource)
      // Decoration only. The blank page stays.
      .catch(() => {});
    return () => stop.abort();
  }, [design]);
  let html = source.replace("</style>", () => layout + "</style>");
  if (title)
    html = html.replace(
      /<body>[\s\S]*<\/body>/,
      () =>
        `<body><section class="shown"><p class="book-title">${escape(title)}</p>` +
        (author ? `<p class="author-name">${escape(author)}</p>` : "") +
        "</section></body>",
    );
  else {
    const last = html.lastIndexOf("<section");
    if (last >= 0)
      html =
        html.slice(0, last) +
        '<section class="shown"' +
        html.slice(last + "<section".length);
  }
  return (
    <div className={cn(sheet, className)}>
      {html && (
        <iframe
          title="Sample page"
          tabIndex={-1}
          // No scripts. Same origin only so the page can load its fonts.
          sandbox="allow-same-origin"
          srcDoc={html}
          className="pointer-events-none block size-full"
        />
      )}
    </div>
  );
}

const lines = [100, 96, 99, 62, 0, 100, 97, 100, 94, 100, 41, 0, 98, 100, 73];
/* A page whose design is not known yet. Its lines are read while work runs. */
export function PlainPage({
  title,
  author,
  busy,
  className,
}: {
  title?: string | null;
  author?: string | null;
  busy?: boolean;
  className?: string;
}) {
  return (
    <div className={cn(sheet, "@container", className)}>
      <div className="p-[11cqw]">
        {title ? (
          <div className="pt-[24cqw] text-center wrap-anywhere">
            <p className="line-clamp-5 text-[8.5cqw] leading-tight font-semibold tracking-tight">
              {title}
            </p>
            {author && <p className="mt-[5cqw] text-[5cqw]">{author}</p>}
          </div>
        ) : (
          <>
            <div className="mx-auto mt-[10cqw] mb-[12cqw] h-[4cqw] w-1/2 rounded-full bg-border-hover" />
            {lines.map((width, i) => (
              <div
                key={i}
                style={{ width: width + "%", animationDelay: i * 120 + "ms" }}
                className={cn(
                  "mb-[3.4cqw] h-[2cqw] rounded-full",
                  width && "bg-accent-active",
                  width && busy && "motion-safe:animate-read",
                )}
              />
            ))}
          </>
        )}
      </div>
    </div>
  );
}
