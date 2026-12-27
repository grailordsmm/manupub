import type { ReactNode } from "react";
import { cn } from "cn";

export const tag =
  "inline-flex min-h-6 items-center gap-1.5 rounded-full bg-accent-active px-2.5 text-sm font-normal text-foreground";

/* A short fact in place of a sentence. */
export function Tag({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return <span className={cn(tag, className)}>{children}</span>;
}
