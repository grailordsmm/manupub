import { Check, ChevronDown } from "lucide-react";
import { Select } from "radix-ui";
import { useEffect } from "react";
import { ChoiceCard, joined } from "@/components/choice-card";
import { Info } from "@/components/info";
import { FormField } from "@/components/form-field";
import { Section } from "@/components/section";
import { RadioGroup } from "@/components/ui/radio-group";
import type { Fonts } from "./api";
import type { Workspace } from "./useBook";
import catalog from "./fonts.json";

type Role = keyof Fonts;
const names = new Map(catalog.map((f) => [f.id, f.name]));
const kinds: [string, string][] = [
  ["serif", "Serif"],
  ["sans-serif", "Sans Serif"],
  ["display", "Display"],
  ["script", "Script"],
];
const roles: [Role, string][] = [
  ["title", "Book Title"],
  ["subtitle", "Subtitle"],
  ["author", "Author Name"],
  ["headings", "Headings"],
  ["body", "Body Text"],
];

export function fontNames(fonts?: Fonts | null) {
  const used = roles.map(([role]) => fonts?.[role]).filter((id) => !!id);
  return Array.from(new Set(used), (id) => names.get(id!)).join(", ");
}

const registered = new Set<string>();
function registerFace(id: string) {
  if (!names.has(id) || registered.has(id)) return;
  const face = new FontFace("sample-" + id, `url(/api/fonts/${id}.ttf)`, {
    display: "swap",
  });
  document.fonts.add(face);
  registered.add(id);
  face.loaded.catch(() => {
    registered.delete(id);
    document.fonts.delete(face);
  });
}

// Load a few rows ahead of the scroll position, including keyboard jumps.
function watchFonts(viewport: HTMLDivElement | null) {
  if (!viewport) return;
  const observer = new IntersectionObserver(
    (entries) => {
      for (const entry of entries) {
        if (!entry.isIntersecting) continue;
        registerFace(entry.target.getAttribute("data-font")!);
        observer.unobserve(entry.target);
      }
    },
    { root: viewport, rootMargin: "200px 0px" },
  );
  viewport
    .querySelectorAll("[data-font]")
    .forEach((row) => observer.observe(row));
  return () => observer.disconnect();
}

function fontOption(id: string, name: string) {
  return (
    <Select.Item
      key={id}
      value={id}
      data-font={id === "template" ? undefined : id}
      textValue={name}
      className="flex min-h-10 cursor-pointer items-center justify-between gap-2 rounded-sm px-2 py-1 text-foreground outline-none select-none data-font:pl-6 data-[state=checked]:bg-selected data-[highlighted]:bg-accent-active! pointer-coarse:min-h-11"
    >
      <Select.ItemText>
        <span
          className={id === "template" ? "text-sm" : "text-[18px] leading-normal"}
          style={
            id === "template" ? undefined : { fontFamily: `"sample-${id}"` }
          }
        >
          {name}
        </span>
      </Select.ItemText>
      <Select.ItemIndicator>
        <Check className="size-4 shrink-0" />
      </Select.ItemIndicator>
    </Select.Item>
  );
}

export function FontChoices({ w }: { w: Workspace }) {
  const s = w.settings!;
  const fonts = s.fonts;
  useEffect(() => {
    for (const id of Object.values(fonts || {})) {
      if (id) registerFace(id);
    }
  }, [fonts]);
  return (
    <Section
      title="Fonts"
      className="fonts"
      info={
        <Info label="About fonts">
          <p>Your chosen fonts are included in the EPUB.</p>
          <p>Some reading apps let readers choose a different font.</p>
        </Info>
      }
    >
      <RadioGroup
        aria-label="Fonts"
        className={joined + " grid-cols-2"}
        value={fonts ? "custom" : "template"}
        onValueChange={(v) => {
          if (fonts) w.setCustomFonts(fonts);
          w.change({ fonts: v === "custom" ? w.customFonts || {} : null });
        }}
      >
        <ChoiceCard value="template" title="Template Fonts" />
        <ChoiceCard value="custom" title="Customize Fonts" />
      </RadioGroup>
      {fonts && (
        <div className="mt-5 grid gap-5 @md:grid-cols-2">
          {roles.map(([role, label]) => {
            const offered = catalog.filter((f) => role !== "body" || f.body);
            const id = fonts[role];
            return (
              <Select.Root
                key={role}
                name={role + "Font"}
                value={id || "template"}
                onValueChange={(value) =>
                  w.change({
                    fonts: {
                      ...fonts,
                      [role]: value === "template" ? null : value,
                    },
                  })
                }
              >
                <FormField label={label} className="min-w-0">
                  <Select.Trigger
                    data-font-role={role}
                    className="flex min-h-10 w-full min-w-0 items-center justify-between gap-2 rounded-md border border-border bg-background px-3 text-left font-normal text-foreground outline-none transition-[border-color,background-color] hover:border-border-hover focus:border-selected-border focus:bg-selected data-[state=open]:border-selected-border data-[state=open]:bg-selected pointer-coarse:min-h-11 [&>span]:truncate"
                  >
                    <Select.Value />
                    <Select.Icon asChild>
                      <ChevronDown className="size-4 shrink-0 text-muted-foreground" />
                    </Select.Icon>
                  </Select.Trigger>
                </FormField>
                <Select.Portal>
                  <Select.Content
                    position="popper"
                    sideOffset={5}
                    collisionPadding={12}
                    className="z-50 max-h-[min(22.75rem,var(--radix-select-content-available-height))] w-[max(17rem,var(--radix-select-trigger-width))] max-w-[calc(100vw-24px)] overflow-hidden rounded-lg bg-popover text-popover-foreground shadow-menu"
                  >
                    <Select.Viewport
                      ref={watchFonts}
                      className="scroll-pt-10 overscroll-contain px-1 pb-1 [scrollbar-width:thin]! [&::-webkit-scrollbar]:block!"
                    >
                      <div className="pt-1">
                        {fontOption("template", "Template Font")}
                      </div>
                      {kinds.map(([kind, name]) => {
                        const group = offered.filter((f) => f.kind === kind);
                        return (
                          group.length > 0 && (
                            <Select.Group key={kind}>
                              <Select.Label className="sticky top-0 z-10 bg-popover py-1 text-sm font-semibold tracking-[0.08em] text-foreground uppercase">
                                <span className="block rounded-sm bg-secondary px-2 py-1.5">
                                  {name}
                                </span>
                              </Select.Label>
                              {group.map((f) => fontOption(f.id, f.name))}
                            </Select.Group>
                          )
                        );
                      })}
                    </Select.Viewport>
                  </Select.Content>
                </Select.Portal>
              </Select.Root>
            );
          })}
        </div>
      )}
    </Section>
  );
}
