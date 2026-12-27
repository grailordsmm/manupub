import type { ReactNode } from "react";
import { cn } from "cn";
import { RadioGroupItem } from "@/components/ui/radio-group";

/* For a RadioGroup whose choices are joined cells as wide as the panel. */
export const joined =
  "-mx-(--pad) gap-px border-y border-border bg-border [&>label]:px-(--pad)";

/* One choice of a RadioGroup, shown as a cell that can be clicked anywhere. */
export function ChoiceCard({
  value,
  disabled,
  title,
  aside,
  className,
  children,
}: {
  value: string;
  disabled?: boolean;
  title: string;
  /* A tag at the end of the title row. */
  aside?: ReactNode;
  className?: string;
  children?: ReactNode;
}) {
  return (
    <label
      className={cn(
        "relative block bg-muted py-4 text-sm transition-colors before:absolute before:inset-y-0 before:left-0 before:w-0.5 not-has-disabled:not-has-data-[state=checked]:hover:bg-accent has-disabled:bg-disabled has-disabled:text-muted-foreground has-data-[state=checked]:bg-card has-data-[state=checked]:before:bg-primary has-focus-visible:z-1 has-focus-visible:outline-2 has-focus-visible:-outline-offset-2 has-focus-visible:outline-ring",
        className,
      )}
    >
      <span className="flex min-h-6 items-center gap-2.5 font-medium">
        <RadioGroupItem
          value={value}
          disabled={disabled}
          className="data-[state=checked]:border-selected-foreground focus-visible:outline-none [&_svg]:fill-selected-foreground [&_svg]:text-selected-foreground"
        />
        {title}
        {aside && <span className="ml-auto shrink-0">{aside}</span>}
      </span>
      {children}
    </label>
  );
}
