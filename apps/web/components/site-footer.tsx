const links = [
  ["Formatting", "/formatting-guidelines/"],
  ["Security", "/security/"],
  ["Privacy", "/privacy/"],
  ["Terms", "/terms/"],
  ["Blog", "/posts/"],
  ["Contact", "mailto:contact@bookhiiv.com"],
];

/* The same row of pages everywhere. A divider sits before every link but the
   first. On a narrow screen the row wraps, and the clipped left edge hides the
   divider that would start a line. */
export function SiteFooter() {
  return (
    <footer className="border-t">
      <nav
        aria-label="Footer"
        className="mx-auto max-w-[1448px] px-4 py-8 text-sm sm:px-6"
      >
        <div className="mx-auto w-fit overflow-x-clip">
          <ul className="-ml-0.5 flex flex-wrap gap-y-2">
            {links.map(([label, href]) => (
              <li
                key={href}
                className="flex items-center before:h-4 before:w-px before:bg-border-hover"
              >
                <a
                  href={href}
                  className="inline-flex items-center px-4 py-1 text-muted-foreground transition-colors hover:text-foreground focus-visible:text-foreground sm:px-5 pointer-coarse:min-h-11"
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </div>
      </nav>
    </footer>
  );
}
