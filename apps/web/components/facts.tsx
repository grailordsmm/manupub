import { cn } from "cn";

/* Joined cells with a quiet label above each value. Empty ones are left out. */
export function Facts({
  items,
  className,
}: {
  items: [label: string, value: string | number | undefined][];
  className?: string;
}) {
  const shown = items.filter(([, value]) => value);
  if (!shown.length) return null;
  return (
    <dl
      data-flush
      className={cn(
        "facts -mx-(--pad) flex flex-wrap gap-px border-y border-border bg-border",
        className,
      )}
    >
      {shown.map(([label, value]) => (
        <div
          key={label}
          className="grow basis-16 bg-muted px-3 py-4 first:pl-(--pad) sm:px-4"
        >
          <dt className="text-sm text-muted-foreground">{label}</dt>
          <dd className="mt-0.5 type-heading whitespace-nowrap tabular-nums">
            {typeof value === "number" ? value.toLocaleString("en") : value}
          </dd>
        </div>
      ))}
    </dl>
  );
}
