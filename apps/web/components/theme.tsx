"use client";

import { useRef, useSyncExternalStore } from "react";
import { cn } from "cn";
import { Monitor, Moon, Sun } from "lucide-react";
import { RadioGroup } from "radix-ui";

const themes = [
  ["system", "System", Monitor],
  ["light", "Light", Sun],
  ["dark", "Dark", Moon],
] as const;
type Theme = (typeof themes)[number][0];
const key = "theme";
const darkSystem = "(prefers-color-scheme: dark)";

/* Runs before the first paint, so a dark page never flashes white. */
export const themeScript = `(()=>{let t;try{t=localStorage.getItem("${key}")}catch{}document.documentElement.classList.toggle("dark",t==="dark"||(t!=="light"&&matchMedia("${darkSystem}").matches))})()`;

/* One choice, shared by every switcher on the page. It lasts for the visit
   where the browser blocks storage. */
let theme: Theme | undefined;
const listeners = new Set<() => void>();

function parse(value: string | null): Theme {
  return value === "light" || value === "dark" ? value : "system";
}
function current() {
  if (!theme) {
    try {
      theme = parse(localStorage.getItem(key));
    } catch {
      theme = "system";
    }
  }
  return theme;
}
function apply() {
  const root = document.documentElement;
  const dark =
    current() === "dark" ||
    (current() === "system" && matchMedia(darkSystem).matches);
  if (dark !== root.classList.contains("dark")) {
    // Controls that fade their colors would trail behind the page.
    root.dataset.themeChanging = "";
    root.classList.toggle("dark", dark);
    getComputedStyle(root).color;
    requestAnimationFrame(() =>
      requestAnimationFrame(() => delete root.dataset.themeChanging),
    );
  }
  listeners.forEach((listener) => listener());
}
/* The new theme spreads in a circle from the chosen button. */
let reveal: ViewTransition | undefined;
function spread(from: Element) {
  const root = document.documentElement;
  const box = from.getBoundingClientRect();
  const x = box.left + box.width / 2,
    y = box.top + box.height / 2;
  const reach = Math.hypot(
    Math.max(x, innerWidth - x),
    Math.max(y, innerHeight - y),
  );
  root.style.setProperty("--reveal-at", `${x}px ${y}px`);
  root.style.setProperty("--reveal-reach", `${reach}px`);
  root.dataset.themeReveal = "";
  const current = (reveal = document.startViewTransition(apply));
  // A quick second choice skips the first one.
  current.ready.catch(() => {});
  void current.finished.finally(() => {
    if (reveal === current) delete root.dataset.themeReveal;
  });
}
function choose(value: Theme, from?: Element | null) {
  theme = value;
  try {
    if (value === "system") localStorage.removeItem(key);
    else localStorage.setItem(key, value);
  } catch {
    // The choice still applies to this page.
  }
  const dark =
    value === "dark" || (value === "system" && matchMedia(darkSystem).matches);
  if (
    from &&
    dark !== document.documentElement.classList.contains("dark") &&
    "startViewTransition" in document &&
    !matchMedia("(prefers-reduced-motion: reduce)").matches
  )
    spread(from);
  else apply();
}
/* Another tab changed the choice. The key is null when storage is cleared. */
function follow(event: StorageEvent) {
  if (event.key !== key && event.key !== null) return;
  theme = parse(event.key === null ? null : event.newValue);
  apply();
}
function subscribe(listener: () => void) {
  if (!listeners.size) {
    matchMedia(darkSystem).addEventListener("change", apply);
    window.addEventListener("storage", follow);
  }
  listeners.add(listener);
  return () => {
    listeners.delete(listener);
    if (!listeners.size) {
      matchMedia(darkSystem).removeEventListener("change", apply);
      window.removeEventListener("storage", follow);
    }
  };
}

/* Smaller than the logo beside it on phones and tablets. */
const size = "size-8 max-lg:size-7 pointer-coarse:size-7";
/* A finger can still hit 44 pixels in height, beyond the visible button. */
const reach =
  "after:absolute after:inset-x-0 after:-inset-y-2 first-of-type:after:-left-2 last-of-type:after:-right-2";

export function ThemeSwitcher({ className }: { className?: string }) {
  // The static page does not know the choice, so nothing is marked at first.
  const value = useSyncExternalStore(subscribe, current, () => "");
  const group = useRef<HTMLDivElement>(null);
  const at = themes.findIndex(([id]) => id === value);
  return (
    <RadioGroup.Root
      ref={group}
      aria-label="Theme"
      orientation="horizontal"
      value={value}
      onValueChange={(next) =>
        choose(next as Theme, group.current?.querySelector(`[value="${next}"]`))
      }
      className={cn(
        "relative flex w-fit shrink-0 rounded-full bg-background shadow-base",
        className,
      )}
    >
      {at >= 0 && (
        <span
          aria-hidden="true"
          data-slot="theme-thumb"
          style={{ transform: `translateX(${at * 100}%)` }}
          className={cn(
            size,
            "absolute top-0 left-0 rounded-full bg-accent shadow-base transition-transform duration-300 ease-in-out motion-reduce:transition-none",
          )}
        />
      )}
      {themes.map(([id, name, Icon]) => (
        <RadioGroup.Item
          key={id}
          value={id}
          aria-label={name}
          className={cn(
            size,
            reach,
            "relative grid place-items-center rounded-full text-muted-foreground transition-colors hover:text-foreground data-[state=checked]:text-foreground",
          )}
        >
          <Icon
            className="size-4 max-lg:size-3.5 pointer-coarse:size-3.5"
            aria-hidden="true"
          />
        </RadioGroup.Item>
      ))}
    </RadioGroup.Root>
  );
}
