import type { ReactNode } from "react";
import { Link2 } from "lucide-react";
import ReactMarkdown, { type Components } from "react-markdown";
import remarkGfm from "remark-gfm";
import { ManuscriptPages } from "@/components/manuscript-pages";
import { Checkbox } from "@/components/ui/checkbox";

/* The parts of a parsed Markdown node that are used here. */
type Node = {
  type: string;
  tagName?: string;
  value?: string;
  properties?: Record<string, unknown>;
  children?: Node[];
};

const text = (node: Node): string =>
  node.value ?? (node.children ?? []).map(text).join("");
const find = (node: Node, tag: string): Node[] =>
  (node.children ?? []).flatMap((child) =>
    child.tagName === tag ? [child] : find(child, tag),
  );

/* The address of a heading within its page. */
export const headingId = (title: string) =>
  title
    .toLowerCase()
    .replace(/['’]/g, "")
    .replace(/[^\p{L}\p{N}]+/gu, "-")
    .replace(/^-|-$/g, "");

/* Gives headings an address. Tables of three or more columns stack on phones,
   so their cells carry the column name, and roles keep the table readable to
   screen readers. */
function annotate() {
  return (tree: Node) => {
    for (const tag of ["h2", "h3"])
      for (const heading of find(tree, tag))
        heading.properties = {
          ...heading.properties,
          id: headingId(text(heading)),
        };
    for (const table of find(tree, "table")) {
      const names = find(table, "th").map(text);
      if (names.length < 3) continue;
      table.properties = { className: ["stacks"], role: "table" };
      for (const tag of ["thead", "tbody"])
        for (const group of find(table, tag))
          group.properties = { role: "rowgroup" };
      for (const row of find(table, "tr")) {
        row.properties = { role: "row" };
        for (const cell of find(row, "th"))
          cell.properties = { ...cell.properties, role: "columnheader" };
        find(row, "td").forEach((cell, i) => {
          cell.properties = {
            ...cell.properties,
            role: "cell",
            "data-label": names[i],
          };
        });
      }
    }
  };
}

/* A heading that links to itself, so its address can be copied. */
export function HeadingLink({
  id,
  children,
}: {
  id?: string;
  children: ReactNode;
}) {
  return (
    <a href={`#${id}`} className="heading-link group">
      {children}
      <Link2
        size={16}
        aria-hidden="true"
        className="ms-2 inline text-muted-foreground opacity-0 transition-opacity group-hover:opacity-100 group-focus-visible:opacity-100"
      />
    </a>
  );
}

const components: Components = {
  // The title of the page is the only first-level heading.
  h1: "h2",
  h2: ({ id, children }) => (
    <h2 id={id}>
      <HeadingLink id={id}>{children}</HeadingLink>
    </h2>
  ),
  h3: ({ id, children }) => (
    <h3 id={id}>
      <HeadingLink id={id}>{children}</HeadingLink>
    </h3>
  ),
  table: ({ node, ...props }) => (
    <div className="overflow-x-auto">
      <table {...props} />
    </div>
  ),
  // A task gets our own checkbox in place of the disabled one.
  input: () => null,
  li: ({ node, className, children, ...props }) =>
    className?.includes("task-list-item") ? (
      <li className={className}>
        <label className="flex items-start gap-3 py-1.5 pointer-coarse:min-h-11">
          <Checkbox className="mt-1" />
          <span>{children}</span>
        </label>
      </li>
    ) : (
      <li className={className} {...props}>
        {children}
      </li>
    ),
  pre: ({ node, children }) => {
    const code = node?.children[0];
    const language =
      code?.type === "element" ? code.properties.className : undefined;
    return Array.isArray(language) &&
      language.includes("language-manuscript") ? (
      <ManuscriptPages source={text(code as Node)} />
    ) : (
      <pre>{children}</pre>
    );
  },
};

/* Text written in Markdown. Raw HTML is left out. */
export function Markdown({ children }: { children: string }) {
  return (
    <ReactMarkdown
      skipHtml
      remarkPlugins={[remarkGfm]}
      rehypePlugins={[annotate]}
      components={components}
    >
      {children}
    </ReactMarkdown>
  );
}
