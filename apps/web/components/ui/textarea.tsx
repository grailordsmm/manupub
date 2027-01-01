import * as React from "react";
import { cn } from "cn";

function Textarea({ className, ...props }: React.ComponentProps<"textarea">) {
  return (
    <textarea
      data-slot="textarea"
      className={cn(
        "min-h-40 w-full min-w-0 resize-y rounded-md border border-border bg-background px-3 py-2 text-base font-normal text-foreground transition-[border-color,background-color,box-shadow] outline-none sm:text-sm selection:bg-primary selection:text-primary-foreground placeholder:text-disabled-foreground disabled:cursor-not-allowed",
        "not-disabled:not-focus:not-aria-invalid:hover:border-border-hover focus:border-selected-border focus:bg-selected disabled:bg-disabled aria-invalid:border-destructive aria-invalid:shadow-field-error",
        className,
      )}
      {...props}
    />
  );
}

export { Textarea };
