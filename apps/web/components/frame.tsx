import type { ReactNode } from "react";
import { cn } from "cn";

/* Marks a corner where two lines of the frame meet. */
function Cross({ className }: { className: string }) {
  return (
    <span
      aria-hidden="true"
      className={cn(
        "pointer-events-none absolute z-1 size-[21px] before:absolute before:inset-x-0 before:top-[10px] before:h-px before:bg-border-hover after:absolute after:inset-y-0 after:left-[10px] after:w-px after:bg-border-hover",
        className,
      )}
    />
  );
}

/* The outline around the landing page and every step. Its children are cells
   that share their lines. */
export function Frame({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        "relative mt-6 divide-y divide-border border sm:mt-12",
        className,
      )}
    >
      <Cross className="-top-[11px] -left-[11px]" />
      {children}
      <Cross className="-right-[11px] -bottom-[11px]" />
    </div>
  );
}
