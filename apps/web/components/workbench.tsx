import type { ReactNode } from "react";

/* The frame for every step with choices: controls on the left, the book on
   the right. The panel grows with the controls, so none hide in a scroll area,
   and the preview stays in view while the page scrolls. The buttons end the
   panel and never float over it. On phones it is one column. */
export function Workbench({
  preview,
  actions,
  children,
}: {
  preview: ReactNode;
  actions?: ReactNode;
  children: ReactNode;
}) {
  return (
    <div className="workbench grid md:min-h-(--panel-height) grid-cols-[minmax(0,1fr)] overflow-clip [--pad:1rem] sm:[--pad:2rem] md:[--pad:1.5rem] lg:[--pad:2rem] md:grid-cols-2 md:grid-rows-[minmax(0,1fr)_auto] lg:grid-cols-[11fr_10fr]">
      <div className="@container relative min-w-0 px-(--pad) py-8 sm:py-10">
        {children}
      </div>
      <div className="live min-w-0 bg-stage md:col-start-2 md:row-span-2 md:row-start-1">
        {/* Centered in the window once the page scrolls. */}
        <div className="md:sticky md:top-[max(0px,(100dvh-var(--panel-height))/2)] md:h-(--panel-height)">
          {preview}
        </div>
      </div>
      {actions && (
        <div className="actions @container border-t border-border px-(--pad) py-3 md:min-h-16">
          <div className="flex items-center gap-2">{actions}</div>
        </div>
      )}
    </div>
  );
}
