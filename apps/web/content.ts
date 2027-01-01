import { existsSync, readdirSync, readFileSync } from "node:fs";
import { join } from "node:path";
import matter from "gray-matter";

type Kind = "posts" | "pages";
export type Entry = {
  slug: string;
  title: string;
  /* A fuller title for search results, if the heading is too short. Pages only. */
  searchTitle?: string;
  description: string;
  body: string;
  /* Year, month and day. Posts only. */
  date: string;
  /* The last real change to the text, if later. Posts only. */
  updated?: string;
  category?: string;
  image?: string;
  imageAlt: string;
  /* Shows the page as a guide with a menu of its sections. */
  guide: boolean;
  /* The advice beside the title of a guide, and why. */
  tip?: string;
  tipNote?: string;
  /* The section of a guide whose subsections stand side by side. */
  columns?: string;
};

/* Addresses that belong to the site itself. */
const reserved = [
  "about",
  "api",
  "contact",
  "index",
  "media",
  "posts",
  "privacy",
  "publishing",
  "samples",
  "security",
];

function read(kind: Kind, name: string) {
  const file = `content/${kind}/${name}`;
  const fail = (reason: string): never => {
    throw new Error(`${file}: ${reason}`);
  };
  const slug = name.slice(0, -3);
  if (!/^[a-z0-9]+(-[a-z0-9]+)*$/.test(slug))
    fail("use lowercase letters, numbers and single hyphens in the file name.");
  if (kind === "pages" && reserved.includes(slug))
    fail("this address is already in use. Rename the file.");
  const { data, content } = matter(
    readFileSync(join(process.cwd(), file), "utf8"),
  );
  for (const field of ["title", "description"])
    if (typeof data[field] !== "string" || !data[field].trim())
      fail(`add a ${field}.`);
  if (data.draft !== undefined && typeof data.draft !== "boolean")
    fail("set draft to true or false, without quotes.");
  // YAML reads an unquoted date as midnight UTC.
  const day = (value: unknown) =>
    value instanceof Date && !Number.isNaN(value.getTime())
      ? value.toISOString().slice(0, 10)
      : "";
  const date = day(data.date);
  const updated = day(data.updated);
  if (kind === "posts" && !date) fail("add a date, such as 2026-12-28.");
  if (data.updated !== undefined && (!updated || updated < date))
    fail(
      "set updated to a date such as 2026-12-28, not before the post’s date.",
    );
  if (data.columns && !content.includes(`## ${data.columns}`))
    fail(`no section is called ${data.columns}.`);
  if (data.image && !existsSync(join(process.cwd(), "public", data.image)))
    fail(`${data.image} is not in the public folder.`);
  const entry: Entry = {
    slug,
    title: data.title,
    searchTitle: data.searchTitle,
    description: data.description,
    body: content,
    date,
    updated: updated || undefined,
    category: data.category,
    image: data.image,
    imageAlt: data.imageAlt ?? "",
    guide: data.guide === true,
    tip: data.tip,
    tipNote: data.tipNote,
    columns: data.columns,
  };
  return { entry, draft: data.draft === true };
}

/* Published entries, newest first. Drafts show only in the development server. */
export function entries(kind: Kind) {
  return readdirSync(join(process.cwd(), "content", kind))
    .filter((name) => name.endsWith(".md"))
    .map((name) => read(kind, name))
    .filter(({ draft }) => !draft || process.env.NODE_ENV === "development")
    .map(({ entry }) => entry)
    .sort(
      (a, b) => b.date.localeCompare(a.date) || a.title.localeCompare(b.title),
    );
}

export const formatDate = (date: string) =>
  new Date(date).toLocaleDateString("en-US", {
    dateStyle: "long",
    timeZone: "UTC",
  });

/* A static export needs at least one address for each route. With nothing
   published, this one leads to the not-found page. */
export const slugs = (kind: Kind) => {
  const found = entries(kind).map(({ slug }) => ({ slug }));
  return found.length ? found : [{ slug: "_none" }];
};
