/* The pages of a sample manuscript, from a code block marked “manuscript”.
   “[page break]” starts the next page. A line that starts with “>” is the
   caption, whose first sentence stands out. */
export function ManuscriptPages({ source }: { source: string }) {
  const pages = source.split("[page break]").map((page) => {
    const lines = page.trim().split("\n");
    const caption = lines
      .find((line) => line.startsWith(">"))
      ?.slice(1)
      .trim();
    const [, lead, rest] = caption?.match(/^(.+?\.)\s*(.*)$/) ?? [];
    return { lead, rest, lines: lines.filter((line) => !line.startsWith(">")) };
  });
  return (
    <div className="grid grid-cols-2 gap-x-4 gap-y-6 bg-stage p-4 sm:gap-x-6 sm:gap-y-8 sm:p-6 md:grid-cols-3">
      {pages.map(({ lead, rest, lines }, i) => (
        <figure key={i} className="flex min-w-0 flex-col gap-3 text-sm">
          <div className="paper flex aspect-3/4 flex-col gap-2 rounded-[2px] bg-background p-3 shadow-paper sm:p-5">
            {lines.map((line, j) => (
              <p key={j}>{line}</p>
            ))}
          </div>
          {lead && (
            <figcaption className="text-muted-foreground">
              <span className="font-medium text-foreground">{lead}</span> {rest}
            </figcaption>
          )}
        </figure>
      ))}
    </div>
  );
}
