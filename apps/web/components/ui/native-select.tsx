import * as React from "react";
import { cn } from "cn";
import { ChevronDownIcon } from "lucide-react";

function NativeSelect({
  className,
  size = "default",
  ...props
}: Omit<React.ComponentProps<"select">, "size"> & { size?: "sm" | "default" }) {
  return (
    <div
      className="group/native-select relative w-full"
      data-slot="native-select-wrapper"
    >
      <select
        data-slot="native-select"
        data-size={size}
        className={cn(
          "min-h-10 w-full min-w-0 rounded-md border border-border bg-background px-3 text-base font-normal text-foreground transition-[border-color,background-color,box-shadow] outline-none sm:text-sm pointer-coarse:min-h-11 appearance-none truncate pr-9 selection:bg-primary selection:text-primary-foreground placeholder:text-muted-foreground disabled:cursor-not-allowed disabled:opacity-100 data-[size=sm]:min-h-8",
          "not-disabled:not-focus:not-open:not-aria-invalid:hover:border-border-hover focus:border-selected-border focus:bg-selected open:border-selected-border open:bg-selected disabled:bg-disabled disabled:text-muted-foreground aria-invalid:border-destructive aria-invalid:shadow-field-error",
          className,
        )}
        {...props}
      />
      <ChevronDownIcon
        className="pointer-events-none absolute top-1/2 right-3 size-4 -translate-y-1/2 text-muted-foreground select-none"
        aria-hidden="true"
        data-slot="native-select-icon"
      />
    </div>
  );
}

function NativeSelectOption({
  className,
  ...props
}: React.ComponentProps<"option">) {
  return (
    <option
      data-slot="native-select-option"
      className={cn("bg-popover text-popover-foreground", className)}
      {...props}
    />
  );
}

function NativeSelectOptGroup({
  className,
  ...props
}: React.ComponentProps<"optgroup">) {
  return (
    <optgroup
      data-slot="native-select-optgroup"
      className={cn("bg-popover text-popover-foreground", className)}
      {...props}
    />
  );
}

export { NativeSelect, NativeSelectOptGroup, NativeSelectOption };
