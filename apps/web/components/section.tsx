import { useId, type ReactNode } from "react";
import { cn } from "cn";

/* One group of related controls under a title. Its line runs the full width of
   the panel, which sets --pad. */
export function Section({
  title,
  optional = false,
  lead,
  info,
  aside,
  flush = false,
  className,
  children,
}: {
  title: string;
  optional?: boolean;
  lead?: ReactNode;
  /* An info button beside the title. */
  info?: ReactNode;
  /* A tag at the end of the title row. */
  aside?: ReactNode;
  /* The children are rows as wide as the panel, down to the next section. */
  flush?: boolean;
  className?: string;
  children: ReactNode;
}) {
  const id = useId();
  return (
    <section
      aria-labelledby={id}
      className={cn(
        "-mx-(--pad) mt-8 min-w-0 border-t border-border px-(--pad) py-8 [[data-flush]+&]:-mt-px [section+&]:mt-0",
        flush ? "pb-0 last:border-b" : "last:pb-0",
        className,
      )}
    >
      <div className="flex min-h-8 items-center gap-1.5">
        <h2 id={id} className="type-heading">
          {title}
          {optional && (
            <span className="text-base font-normal tracking-normal text-muted-foreground">
              {" "}
              (Optional)
            </span>
          )}
        </h2>
        {info}
        {aside && <div className="ml-auto">{aside}</div>}
      </div>
      {lead && <p className="mt-1 text-sm text-muted-foreground">{lead}</p>}
      <div
        className={
          flush
            ? "-mx-(--pad) mt-5 divide-y divide-border border-t border-border"
            : "mt-4"
        }
      >
        {children}
      </div>
    </section>
  );
}
