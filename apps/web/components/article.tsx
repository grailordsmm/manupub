import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import { formatDate, type Entry } from "@/content";
import { Tag } from "@/components/tag";

/* One post or page. Raw HTML in the Markdown is left out. */
export function Article({ entry }: { entry: Entry }) {
  return (
    <article>
      <header className="mx-auto max-w-[46rem] px-4 pt-8 sm:px-8 sm:pt-14">
        {entry.date && (
          <p className="mb-4 flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            <time dateTime={entry.date}>{formatDate(entry.date)}</time>
            {entry.category && <Tag>{entry.category}</Tag>}
          </p>
        )}
        <h1 tabIndex={-1} className="display-40 wrap-anywhere">
          {entry.title}
        </h1>
        <p className="mt-4 copy-18 text-muted-foreground">
          {entry.description}
        </p>
        {entry.image && (
          <img src={entry.image} alt={entry.imageAlt} className="mt-8 w-full" />
        )}
      </header>
      <div className="prose mx-auto max-w-[46rem] px-4 pt-8 pb-10 sm:px-8 sm:pb-16">
        <Markdown
          skipHtml
          remarkPlugins={[remarkGfm]}
          // The title is the only first-level heading.
          components={{ h1: "h2" }}
        >
          {entry.body}
        </Markdown>
      </div>
    </article>
  );
}
