"use client";

import { useState, type ComponentProps, type ReactNode } from "react";
import { cn } from "cn";
import { Check, Copy, Download, X } from "lucide-react";
import { ContextMenu } from "radix-ui";

/* The logo as shown in the current theme, whole and still. The files animate
   only through their style element. */
async function still() {
  const dark = document.documentElement.classList.contains("dark");
  const response = await fetch(dark ? "/logo-dark.svg" : "/logo.svg");
  if (!response.ok) throw new Error("The logo did not load.");
  const svg = (await response.text())
    .replace(/<style>[\s\S]*?<\/style>/, "")
    // Some apps and browsers need a size beside the viewBox.
    .replace("<svg ", '<svg width="758" height="156" ');
  return { svg, name: dark ? "manupub-logo-dark" : "manupub-logo" };
}
function save(blob: Blob, name: string) {
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = name;
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 30000);
}
/* The clipboard takes the promise, because Safari refuses a copy that starts
   after the file has loaded. */
function copySvg() {
  return navigator.clipboard.write([
    new ClipboardItem({
      "text/plain": still().then(
        ({ svg }) => new Blob([svg], { type: "text/plain" }),
      ),
    }),
  ]);
}
async function saveSvg() {
  const { svg, name } = await still();
  save(new Blob([svg], { type: "image/svg+xml" }), `${name}.svg`);
}
/* 2274 × 468 pixels on a transparent background. */
async function savePng() {
  const { svg, name } = await still();
  const image = new Image();
  image.src = `data:image/svg+xml,${encodeURIComponent(svg)}`;
  await image.decode();
  const canvas = document.createElement("canvas");
  canvas.width = 758 * 3;
  canvas.height = 156 * 3;
  canvas.getContext("2d")!.drawImage(image, 0, 0, canvas.width, canvas.height);
  const blob = await new Promise<Blob | null>((done) =>
    canvas.toBlob(done, "image/png"),
  );
  if (!blob) throw new Error("The picture could not be made.");
  save(blob, `${name}.png`);
}

const actions = [
  ["Copy SVG", Copy, copySvg, "SVG Copied"],
  ["Download SVG", Download, saveSvg, "SVG Downloaded"],
  ["Download PNG", Download, savePng, "PNG Downloaded"],
] as const;

function Item({
  className,
  ...props
}: ComponentProps<typeof ContextMenu.Item>) {
  return (
    <ContextMenu.Item
      className={cn(
        "flex min-h-9 cursor-pointer items-center gap-2 rounded-md px-2 text-sm outline-none select-none data-highlighted:bg-accent data-highlighted:text-accent-foreground pointer-coarse:min-h-11 [&_svg]:size-4 [&_svg]:shrink-0 [&_svg]:text-muted-foreground",
        className,
      )}
      {...props}
    />
  );
}

/* A right click or long press offers the logo as a file. The menu stays open
   to say whether it worked. */
function LogoMenu({ children }: { children: ReactNode }) {
  const [result, setResult] = useState<{ label: string; ok: boolean }>();
  return (
    // A modal menu would lock scrolling and shift the page.
    <ContextMenu.Root modal={false} onOpenChange={() => setResult(undefined)}>
      <ContextMenu.Trigger asChild>{children}</ContextMenu.Trigger>
      <ContextMenu.Portal>
        <ContextMenu.Content
          aria-label="Logo"
          collisionPadding={8}
          className="z-50 min-w-44 rounded-lg bg-popover p-1 text-popover-foreground shadow-menu data-[state=open]:animate-in data-[state=open]:fade-in-0 motion-reduce:animate-none"
        >
          {actions.map(([label, Icon, run, done]) => {
            const mine = result?.label === label ? result : undefined;
            const Mark = mine ? (mine.ok ? Check : X) : Icon;
            return (
              <Item
                key={label}
                onSelect={(event) => {
                  event.preventDefault();
                  run().then(
                    () => setResult({ label, ok: true }),
                    () => setResult({ label, ok: false }),
                  );
                }}
              >
                <Mark aria-hidden="true" />
                <span aria-live="polite">
                  {mine ? (mine.ok ? done : "Failed, Try Again") : label}
                </span>
              </Item>
            );
          })}
        </ContextMenu.Content>
      </ContextMenu.Portal>
    </ContextMenu.Root>
  );
}

/* The dark logo shows when the page has the class "dark". The files animate
   their own stroke. Without a link the logo is only a picture. */
export function Logo({ href }: { href?: string }) {
  const pictures = (
    <>
      <img
        src="/logo.svg"
        alt="Manupub"
        width={155}
        height={32}
        className="dark:hidden"
      />
      <img
        src="/logo-dark.svg"
        alt="Manupub"
        width={155}
        height={32}
        className="hidden dark:block"
      />
    </>
  );
  return (
    <LogoMenu>
      {href ? (
        <a href={href} aria-label="Manupub Home">
          {pictures}
        </a>
      ) : (
        <div>{pictures}</div>
      )}
    </LogoMenu>
  );
}
