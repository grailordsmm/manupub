import type { ReactNode } from "react";
import { Info as Icon } from "lucide-react";
import { Popover } from "radix-ui";
import { cn } from "cn";
import { Button } from "@/components/ui/button";
import { tag } from "@/components/tag";

/* Background help, one tap away. It opens on a click, because phones have no
   hover. Never put a warning or an error in here. */
export function Info({
  label,
  text,
  children,
}: {
  label: string;
  /* Shows this word as a tag instead of the icon. */
  text?: string;
  children: ReactNode;
}) {
  return (
    <Popover.Root>
      <Popover.Trigger asChild>
        {text ? (
          <button
            type="button"
            aria-label={label}
            className={cn(
              tag,
              "shrink-0 transition-colors hover:bg-border-hover pointer-coarse:min-h-11",
            )}
          >
            {text}
          </button>
        ) : (
          <Button
            type="button"
            variant="ghost"
            size="icon-sm"
            aria-label={label}
            className="shrink-0 text-muted-foreground"
          >
            <Icon />
          </Button>
        )}
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Content
          aria-label={label}
          sideOffset={6}
          collisionPadding={16}
          className="z-50 w-72 max-w-[calc(100vw-2rem)] space-y-2 rounded-lg bg-popover p-4 text-sm text-pretty text-popover-foreground shadow-menu outline-none"
        >
          {children}
        </Popover.Content>
      </Popover.Portal>
    </Popover.Root>
  );
}
