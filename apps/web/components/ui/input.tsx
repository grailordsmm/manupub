import * as React from "react";
import { cn } from "cn";

function Input({ className, type, ...props }: React.ComponentProps<"input">) {
  return (
    <input
      type={type}
      data-slot="input"
      className={cn(
        "min-h-10 w-full min-w-0 rounded-md border border-border bg-background px-3 text-base font-normal text-foreground transition-[border-color,background-color,box-shadow] outline-none sm:text-sm pointer-coarse:min-h-11 selection:bg-primary selection:text-primary-foreground file:inline-flex file:h-7 file:border-0 file:bg-transparent file:text-sm file:font-medium file:text-foreground placeholder:text-disabled-foreground disabled:cursor-not-allowed read-only:bg-disabled read-only:text-muted-foreground",
        "not-disabled:not-read-only:not-focus:not-aria-invalid:hover:border-border-hover focus:border-selected-border focus:bg-selected disabled:bg-disabled aria-invalid:border-destructive aria-invalid:shadow-field-error",
        className,
      )}
      {...props}
    />
  );
}

export { Input };
