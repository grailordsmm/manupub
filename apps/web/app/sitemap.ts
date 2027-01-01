import type { MetadataRoute } from "next";
import { entries } from "@/content";
import { origin } from "@/seo";

export const dynamic = "force-static";
/* Add a new React page here. Markdown pages and posts are found by themselves. */
const pages = ["", "about", "contact", "posts", "privacy", "security", "terms"];

export default function sitemap(): MetadataRoute.Sitemap {
  return [
    ...pages.map((page) => ({ url: origin + (page ? `/${page}/` : "/") })),
    ...entries("pages").map(({ slug }) => ({ url: `${origin}/${slug}/` })),
    ...entries("posts").map(({ slug, date, updated }) => ({
      url: `${origin}/posts/${slug}/`,
      lastModified: updated ?? date,
    })),
  ];
}
