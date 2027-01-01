import type { ReactNode } from "react";

/* The one frame for every wait: the book on the left, the work on the right.
   It keeps its place from upload to the finished file, and only grows when the
   stages need more room than the window has. */
export function Process({
  page,
  title,
  lead,
  children,
}: {
  page: ReactNode;
  title: string;
  lead?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="process grid md:min-h-(--panel-height) overflow-hidden [--pad:1rem] sm:[--pad:2rem] md:grid-cols-[2fr_3fr] lg:[--pad:3rem]">
      <div
        aria-hidden="true"
        className="grid place-items-center bg-stage p-6 md:p-10"
      >
        <div className="w-28 md:w-full md:max-w-64">{page}</div>
      </div>
      <div className="flex min-w-0 flex-col justify-center px-(--pad) py-8 sm:py-10">
        <h1 tabIndex={-1} className="type-title">
          {title}
        </h1>
        {lead && (
          <p className="mt-2 text-pretty wrap-anywhere text-muted-foreground">
            {lead}
          </p>
        )}
        {children}
      </div>
    </div>
  );
}
