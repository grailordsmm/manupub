import type { ReactNode } from "react";
import { File } from "lucide-react";
import { Frame } from "@/components/frame";
import { SiteFooter } from "@/components/site-footer";
import { Button } from "@/components/ui/button";

function BookHiivLogo() {
  return (
    <span
      translate="no"
      className="inline-flex items-center gap-1 text-xl leading-none font-medium uppercase"
    >
      <img
        src="/bookhiiv.svg"
        alt=""
        width={32}
        height={34}
        className="animate-brand-swing"
      />
      BookHiiv
    </span>
  );
}

/* The same header on every page. The logo leads home from the others. */
export function SiteHeader({ home = false }: { home?: boolean }) {
  return (
    <header className="border-b">
      <div className="mx-auto flex h-[61px] max-w-[1448px] items-center px-4 sm:px-6">
        {home ? (
          <BookHiivLogo />
        ) : (
          <a href="/" aria-label="BookHiiv Home">
            <BookHiivLogo />
          </a>
        )}
      </div>
    </header>
  );
}

/* The surroundings of the blog and the written pages. */
export function Site({ children }: { children: ReactNode }) {
  return (
    <div id="top">
      <SiteHeader />
      <main className="mx-auto w-full max-w-[1128px] px-4 pb-12 sm:px-6">
        <Frame className="sm:mt-[45px]">
          {children}
          <section className="flex flex-col gap-6 px-4 py-8 sm:flex-row sm:items-center sm:justify-between sm:px-8 sm:py-10">
            <h2 className="heading-28 sm:heading-32">
              Ready to Make Your eBook?
            </h2>
            <Button asChild size="lg" className="shrink-0">
              <a href="/">
                <File />
                Choose Your File
              </a>
            </Button>
          </section>
        </Frame>
      </main>
      <SiteFooter />
    </div>
  );
}
