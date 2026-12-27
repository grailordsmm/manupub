import type { ReactElement } from "react";
import { Tooltip as Primitive } from "radix-ui";

/* Names an icon button on hover and on keyboard focus. The button still needs
   its own aria-label, because touch screens never show this. */
export function Tooltip({
  text,
  children,
}: {
  text: string;
  children: ReactElement;
}) {
  return (
    <Primitive.Provider delayDuration={300} disableHoverableContent>
      <Primitive.Root>
        <Primitive.Trigger asChild>{children}</Primitive.Trigger>
        {/* Only the full-screen element is visible while one is open. */}
        <Primitive.Portal
          container={
            typeof document === "undefined"
              ? undefined
              : document.fullscreenElement
          }
        >
          <Primitive.Content
            sideOffset={6}
            collisionPadding={8}
            className="pointer-events-none z-50 rounded-md bg-primary px-2.5 py-1 text-sm text-primary-foreground select-none"
          >
            {text}
            <Primitive.Arrow className="fill-primary" />
          </Primitive.Content>
        </Primitive.Portal>
      </Primitive.Root>
    </Primitive.Provider>
  );
}
