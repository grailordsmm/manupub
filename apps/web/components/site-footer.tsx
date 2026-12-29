"use client";
import { ArrowUp } from "lucide-react";
import type { Caps } from "@/app/api";

/* The same links on every page. Only the landing page passes the capabilities
   and so leaves out disabled formats. Other pages lead back to its sections. */
export function SiteFooter({ caps }: { caps?: Caps }) {
  const enabled = (format: string) => !caps || caps.inputs.includes(format);
  const pdf = enabled("pdf");
  const home = caps ? "" : "/";
  const groups = [
    {
      title: "Explore",
      links: [
        ["Features", "#features"],
        ["How it works", "#how-it-works"],
        ["FAQ", "#faq"],
        ["Blog", "/posts/"],
      ],
    },
    {
      title: "File formats",
      links: [
        [enabled("doc") ? "DOC & DOCX" : "DOCX", "#word"],
        ...(pdf ? [["PDF", "#pdf"]] : []),
        ["EPUB", "#epub"],
      ],
    },
    {
      title: "Book design",
      links: [
        ["Genre previews", "#designs"],
        ...(pdf ? [["Page layout", "#faq-layout"]] : []),
        ["Changing templates", "#faq-templates"],
      ],
    },
    {
      title: "Help",
      links: [
        ["Formatting guidelines", "/formatting-guidelines/"],
        ["File retention", "#faq-retention"],
        ["Locked files", "#faq-locked"],
        ["EPUB validation", "#faq-validation"],
        ["Security and Compliance", "/security/"],
        ["Privacy Policy", "/privacy/"],
        ["Terms of Service", "/terms/"],
      ],
    },
  ];
  const link =
    "inline-flex items-center py-1 text-muted-foreground transition-colors hover:text-foreground focus-visible:text-foreground pointer-coarse:min-h-11";

  return (
    <footer className="border-t">
      <div className="mx-auto max-w-[1448px] px-4 py-10 text-sm sm:px-6">
        <nav
          aria-label="Footer"
          className="grid grid-cols-2 gap-x-4 gap-y-8 md:grid-cols-4"
        >
          {groups.map(({ title, links }) => (
            <div key={title}>
              <h2 className="mb-3 font-medium">{title}</h2>
              <ul>
                {links.map(([label, href]) => (
                  <li key={href}>
                    <a
                      href={href.startsWith("#") ? home + href : href}
                      className={link}
                    >
                      {label}
                    </a>
                  </li>
                ))}
              </ul>
            </div>
          ))}
        </nav>
        <div className="mt-10 flex justify-end">
          <a
            href="#top"
            className={link + " gap-1.5"}
            onClick={(event) => {
              if (
                event.metaKey ||
                event.ctrlKey ||
                event.shiftKey ||
                event.altKey
              )
                return;
              event.preventDefault();
              // Native fragment navigation would jump before the smooth scroll.
              history.replaceState(history.state, "", "#top");
              document
                .querySelector<HTMLElement>("main h1")
                ?.focus({ preventScroll: true });
              window.scrollTo({ top: 0, behavior: "smooth" });
            }}
          >
            Back to top <ArrowUp size={14} aria-hidden="true" />
          </a>
        </div>
      </div>
    </footer>
  );
}
