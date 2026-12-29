"use client";
import { useEffect, useRef, useState } from "react";
import { ChevronDown } from "lucide-react";
import { cn } from "cn";

type Item = { id: string; title: string };

/* Where the reader is in a long page. The menu stays beside the text on wide
   screens and folds into a bar above it on small ones. */
export function Contents({ items }: { items: Item[] }) {
  const [current, setCurrent] = useState("");
  const menu = useRef<HTMLDetailsElement>(null);

  useEffect(() => {
    let frame = 0;
    function update() {
      frame = 0;
      // The last section whose top has passed the upper part of the window.
      const passed = items.filter(({ id }) => {
        const top = document.getElementById(id)?.getBoundingClientRect().top;
        return top !== undefined && top <= 140;
      });
      setCurrent(passed.at(-1)?.id ?? "");
    }
    const schedule = () => {
      frame ||= requestAnimationFrame(update);
    };
    update();
    window.addEventListener("scroll", schedule, { passive: true });
    window.addEventListener("resize", schedule);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", schedule);
      window.removeEventListener("resize", schedule);
    };
  }, [items]);

  const list = (
    <ul className="border-s text-sm">
      {items.map(({ id, title }) => (
        <li key={id}>
          <a
            href={`#${id}`}
            aria-current={id === current ? "true" : undefined}
            onClick={() => menu.current?.removeAttribute("open")}
            className={cn(
              "-ms-px flex items-center border-s py-1.5 ps-4 text-muted-foreground transition-colors hover:text-foreground pointer-coarse:min-h-11",
              id === current && "border-foreground font-medium text-foreground",
            )}
          >
            {title}
          </a>
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <details
        ref={menu}
        className="group sticky top-0 z-2 border-b bg-muted lg:hidden"
      >
        <summary className="flex min-h-12 list-none items-center gap-3 px-4 text-sm sm:px-8 [&::-webkit-details-marker]:hidden">
          <span className="font-medium">On This Page</span>
          <span className="min-w-0 flex-1 truncate text-end text-muted-foreground">
            {items.find(({ id }) => id === current)?.title}
          </span>
          <ChevronDown
            size={16}
            aria-hidden="true"
            className="shrink-0 transition-transform group-open:rotate-180"
          />
        </summary>
        <nav
          aria-label="On This Page"
          className="max-h-[60dvh] overflow-y-auto px-4 pt-1 pb-4 sm:px-8"
        >
          {list}
        </nav>
      </details>
      <div className="hidden border-s px-8 py-10 lg:order-last lg:block">
        <nav aria-label="On This Page" className="sticky top-10">
          <p className="mb-3 text-sm font-medium">On This Page</p>
          {list}
        </nav>
      </div>
    </>
  );
}
