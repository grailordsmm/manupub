import { Logo } from "@/components/logo";
import { MadeWithLove } from "@/components/made-with-love";
import { ThemeSwitcher } from "@/components/theme";

const links = [
  ["About", "/about/"],
  ["Formatting", "/formatting-guidelines/"],
  ["Security", "/security/"],
  ["Privacy", "/privacy/"],
  ["Terms", "/terms/"],
  ["Blog", "/posts/"],
  ["Contact", "mailto:contact@manupub.com"],
];

/* The same row of pages everywhere. A divider sits before every link but the
   first. On a narrow screen the row wraps, and the clipped left edge hides the
   divider that would start a line. Phones and tablets show
   the logo and theme switcher side by side, then the links, then the line about
   countries. On a wide screen the logo stands above the switcher at the left,
   and the links above the countries at the right. During the steps the links
   open a new tab, because leaving would lose the open book. */
export function SiteFooter({
  home = false,
  newTab = false,
}: {
  home?: boolean;
  newTab?: boolean;
}) {
  return (
    <footer className="border-t">
      <div className="mx-auto grid max-w-[1448px] grid-cols-[auto_1fr] items-center gap-6 px-4 py-8 text-sm sm:px-6 lg:gap-y-5">
        <Logo href={home ? undefined : "/"} />
        <ThemeSwitcher className="justify-self-end lg:col-start-1 lg:row-start-2 lg:justify-self-start" />
        <nav
          aria-label="Footer"
          className="col-span-2 -ml-4 w-fit overflow-x-clip sm:-ml-5 lg:col-span-1 lg:col-start-2 lg:row-start-1 lg:ml-0 lg:justify-self-end"
        >
          <ul className="-ml-0.5 flex flex-wrap gap-y-2">
            {links.map(([label, href]) => (
              <li
                key={href}
                className="flex items-center before:h-4 before:w-px before:bg-border-hover lg:last:-mr-5"
              >
                <a
                  href={href}
                  target={
                    newTab && !href.startsWith("mailto:") ? "_blank" : undefined
                  }
                  className="inline-flex items-center px-4 py-1 text-muted-foreground transition-colors hover:text-foreground focus-visible:text-foreground sm:px-5 pointer-coarse:min-h-11"
                >
                  {label}
                </a>
              </li>
            ))}
          </ul>
        </nav>
        <MadeWithLove className="col-span-2 lg:col-span-1 lg:col-start-2 lg:row-start-2 lg:justify-self-end" />
      </div>
    </footer>
  );
}
