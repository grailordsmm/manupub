"use client";

import type { ComponentProps } from "react";
import { Switch as Primitive } from "radix-ui";

export function Switch(props: ComponentProps<typeof Primitive.Root>) {
  return (
    <Primitive.Root
      data-slot="switch"
      className="inline-flex h-5 w-9 shrink-0 cursor-pointer items-center rounded-full bg-input p-0.5 outline-offset-4 transition-colors focus-visible:outline-2 focus-visible:outline-ring data-[state=checked]:bg-primary data-[state=checked]:hover:bg-primary-hover motion-reduce:transition-none"
      {...props}
    >
      <Primitive.Thumb className="size-4 rounded-full bg-background transition-transform data-[state=checked]:translate-x-4 motion-reduce:transition-none" />
    </Primitive.Root>
  );
}
