import * as React from "react";
import { cva, type VariantProps } from "class-variance-authority";
import { cn } from "cn";
import { Slot } from "radix-ui";

import { Tooltip } from "@/components/ui/tooltip";

const buttonVariants = cva(
  "inline-flex items-center justify-center rounded-lg border border-transparent text-center font-medium whitespace-nowrap transition-colors focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring disabled:pointer-events-none disabled:border-border disabled:bg-disabled disabled:text-disabled-foreground aria-invalid:border-destructive aria-invalid:ring-destructive/20 [&_svg]:pointer-events-none [&_svg]:shrink-0 [&_svg:not([class*='size-'])]:size-4",
  {
    variants: {
      variant: {
        default:
          "bg-primary text-primary-foreground hover:bg-primary-hover active:bg-primary-hover",
        outline:
          "border-border bg-background text-foreground hover:bg-accent active:bg-accent-active",
        secondary:
          "bg-secondary text-secondary-foreground hover:bg-accent-active",
        ghost:
          "text-muted-foreground hover:bg-accent hover:text-accent-foreground active:bg-accent-active disabled:border-transparent disabled:bg-transparent",
        link: "text-selected-foreground underline-offset-4 hover:underline",
      },
      size: {
        default: "min-h-10 gap-2 px-5 text-base pointer-coarse:min-h-11",
        xs: "h-6 gap-1 rounded-md px-2 text-xs has-[>svg]:px-1.5 [&_svg:not([class*='size-'])]:size-3",
        sm: "min-h-8 gap-1.5 rounded-md px-3 text-sm pointer-coarse:min-h-11",
        lg: "min-h-12 gap-2 rounded-full px-6 text-base",
        icon: "size-9 rounded-md pointer-coarse:size-11",
        "icon-xs": "size-6 rounded-md [&_svg:not([class*='size-'])]:size-3",
        "icon-sm": "size-8 rounded-md pointer-coarse:size-11",
        "icon-lg": "size-10",
      },
    },
    defaultVariants: {
      variant: "default",
      size: "default",
    },
  },
);

function Button({
  className,
  variant = "default",
  size = "default",
  asChild = false,
  title,
  ...props
}: React.ComponentProps<"button"> &
  VariantProps<typeof buttonVariants> & {
    asChild?: boolean;
  }) {
  const Comp = asChild ? Slot.Root : "button";

  const button = (
    <Comp
      data-slot="button"
      data-variant={variant}
      data-size={size}
      className={cn(buttonVariants({ variant, size, className }))}
      {...props}
    />
  );
  // Shown in our own tooltip, never the browser’s.
  return title ? <Tooltip text={title}>{button}</Tooltip> : button;
}

export { Button, buttonVariants };
