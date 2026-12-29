import { CircleAlert, File, ListChecks } from "lucide-react";
import type { Entry } from "@/content";
import { Contents } from "@/components/contents";
import { HeadingLink, Markdown, headingId } from "@/components/markdown";
import { Tag } from "@/components/tag";
import { TrustHero } from "@/components/trust";
import { Button } from "@/components/ui/button";

/* Cuts Markdown at one level of heading, leaving out code blocks. */
function split(body: string, mark: "## " | "### ") {
  const parts = [{ title: "", body: "" }];
  let code = false;
  for (const line of body.split(/\r?\n/)) {
    if (line.startsWith("```")) code = !code;
    if (!code && line.startsWith(mark))
      parts.push({ title: line.slice(mark.length).trim(), body: "" });
    else parts[parts.length - 1].body += line + "\n";
  }
  return { intro: parts[0].body.trim(), parts: parts.slice(1) };
}

const cell = "px-4 py-8 sm:px-8 sm:py-10";

/* A long page to look things up in. Every second-level section is a cell
   beside the menu. */
export function Guide({ entry }: { entry: Entry }) {
  const { intro, parts } = split(entry.body, "## ");
  const sections = parts.map((part) => ({
    ...part,
    id: headingId(part.title),
  }));
  const checklist = sections.find(({ body }) => /^- \[ \]/m.test(body));
  return (
    <article className="divide-y divide-border">
      <TrustHero
        title={entry.title}
        lead={entry.description}
        panel={
          entry.tip && (
            <div className="w-full rounded-lg bg-background p-6 shadow-small">
              <Tag className="font-medium uppercase">
                <CircleAlert size={14} aria-hidden="true" />
                Important
              </Tag>
              <p className="mt-3 type-heading">{entry.tip}</p>
              {entry.tipNote && (
                <p className="mt-2 text-muted-foreground">{entry.tipNote}</p>
              )}
            </div>
          )
        }
      >
        <Button asChild size="lg">
          <a href="/">
            <File />
            Convert Your Manuscript
          </a>
        </Button>
        {checklist && (
          <Button asChild size="lg" variant="outline">
            <a href={`#${checklist.id}`}>
              <ListChecks />
              See the Checklist
            </a>
          </Button>
        )}
      </TrustHero>
      <div className="lg:grid lg:grid-cols-[minmax(0,1fr)_17rem]">
        <Contents items={sections.map(({ id, title }) => ({ id, title }))} />
        <div className="min-w-0 divide-y divide-border">
          {intro && (
            <div className={"prose guide " + cell}>
              <Markdown>{intro}</Markdown>
            </div>
          )}
          {sections.map(({ id, title, body }) => {
            const columns = title === entry.columns && split(body, "### ");
            return (
              <section
                key={id}
                id={id}
                aria-labelledby={`${id}-title`}
                className="scroll-mt-12 lg:scroll-mt-0"
              >
                <div className={cell}>
                  <h2 id={`${id}-title`} className="type-heading-lg">
                    <HeadingLink id={id}>{title}</HeadingLink>
                  </h2>
                  <div className="prose guide mt-4">
                    <Markdown>{columns ? columns.intro : body}</Markdown>
                  </div>
                </div>
                {columns && (
                  <div className="grid divide-y divide-border border-t md:grid-cols-3 md:divide-x md:divide-y-0">
                    {columns.parts.map((part) => (
                      <div
                        key={part.title}
                        className="prose guide px-4 py-6 sm:px-8 md:px-6 md:py-8 md:first:ps-8"
                      >
                        <h3>{part.title}</h3>
                        <Markdown>{part.body}</Markdown>
                      </div>
                    ))}
                  </div>
                )}
              </section>
            );
          })}
        </div>
      </div>
    </article>
  );
}
