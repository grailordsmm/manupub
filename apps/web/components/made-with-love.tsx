"use client";

import { useEffect, useState } from "react";
import { cn } from "cn";
import { Heart } from "lucide-react";

const countries = [
  "Canada",
  "China",
  "France",
  "India",
  "Kazakhstan",
  "Malaysia",
  "Maldives",
  "Netherlands",
  "Philippines",
  "Singapore",
  "South Korea",
  "Sweden",
  "Turkey",
  "Ukraine",
  "United Kingdom",
  "United States",
  "Vietnam",
];

/* Rolls through the countries in order, from a random one. Screen readers and
   reduced motion get one fixed line. */
export function MadeWithLove({ className }: { className?: string }) {
  // The static page cannot pick at random, so the name appears after loading.
  const [at, setAt] = useState<number>();
  useEffect(() => {
    setAt(Math.floor(Math.random() * countries.length));
    const timer = window.setInterval(
      () => setAt((i = 0) => (i + 1) % countries.length),
      2800,
    );
    return () => window.clearInterval(timer);
  }, []);
  return (
    <p className={cn("text-sm text-muted-foreground", className)}>
      <span className="sr-only">Made with love from around the world</span>
      <span
        aria-hidden="true"
        className="flex items-center gap-1 whitespace-nowrap"
      >
        Made with
        <Heart size={16} className="shrink-0 fill-current text-destructive" />
        from
        <span className="hidden motion-reduce:inline">around the world</span>
        <span className="overflow-hidden motion-reduce:hidden">
          {at !== undefined && (
            <span
              key={at}
              className="block truncate animate-in duration-500 ease-out fade-in-0 slide-in-from-bottom-full"
            >
              {countries[at]}
            </span>
          )}
        </span>
      </span>
    </p>
  );
}
