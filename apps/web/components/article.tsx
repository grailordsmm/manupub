import { formatDate, type Entry } from "@/content";
import { Markdown } from "@/components/markdown";
import { Tag } from "@/components/tag";
import { author } from "@/seo";

/* One post or page. */
export function Article({ entry }: { entry: Entry }) {
  return (
    <article>
      <header className="mx-auto max-w-[46rem] px-4 pt-8 sm:px-8 sm:pt-14">
        {entry.date && (
          <p className="mb-4 flex flex-wrap items-center gap-3 text-sm text-muted-foreground">
            <span>By {author}</span>
            <time dateTime={entry.date}>{formatDate(entry.date)}</time>
            {entry.updated && (
              <span>
                Updated{" "}
                <time dateTime={entry.updated}>
                  {formatDate(entry.updated)}
                </time>
              </span>
            )}
            {entry.category && <Tag>{entry.category}</Tag>}
          </p>
        )}
        <h1 tabIndex={-1} className="type-page-title wrap-anywhere">
          {entry.title}
        </h1>
        <p className="mt-4 type-lead text-muted-foreground">
          {entry.description}
        </p>
        {entry.image && (
          <img src={entry.image} alt={entry.imageAlt} className="mt-8 w-full" />
        )}
      </header>
      <div className="prose mx-auto max-w-[46rem] px-4 pt-8 pb-10 sm:px-8 sm:pb-16">
        <Markdown>{entry.body}</Markdown>
      </div>
    </article>
  );
}
