import type { Metadata } from "next";
import type { Entry } from "@/content";

/* The public address. Search engines need full links. */
export const origin = "https://manupub.com";
/* The author of every post and the publisher of the site. */
export const author = "Manupub";

/* Pages with a link preview of their own in public/share, and its heading. The
   rest use public/share.png. */
const shares: Record<string, [file: string, heading: string]> = {
  "/about/": ["about", "About Manupub"],
  "/contact/": ["contact", "How Can We Help?"],
  "/posts/": ["blog", "Blog"],
  "/privacy/": ["privacy", "Privacy Policy"],
  "/security/": ["security", "Security and Compliance"],
  "/terms/": ["terms", "Terms of Service"],
  "/guide/": ["guide", "Formatting Guide"],
  "/posts/prepare-word-manuscript/": [
    "prepare-word-manuscript",
    "How to Prepare a Word Manuscript for an eBook",
  ],
};
const share = (path: string) => {
  const [file, heading] = shares[path] ?? [
    "",
    "Turn Your Manuscript Into an eBook",
  ];
  return {
    url: origin + (file ? `/share/${file}.png` : "/share.png"),
    width: 1200,
    height: 630,
    alt: `Manupub. ${heading}.`.replace("?.", "?"),
  };
};

/* What search engines and link previews read. Every page needs its own, because
   a canonical address taken from another page would hide this one. */
export function meta(
  path: string,
  title: string,
  description: string,
  post?: Pick<Entry, "date" | "updated" | "image" | "imageAlt">,
): Metadata {
  const url = origin + path;
  const images = post?.image
    ? [{ url: origin + post.image, alt: post.imageAlt }]
    : [share(path)];
  const shared = { url, title, description, siteName: author, images };
  return {
    title,
    description,
    alternates: { canonical: url },
    robots: { "max-image-preview": "large" },
    openGraph: post
      ? {
          ...shared,
          type: "article",
          publishedTime: post.date,
          modifiedTime: post.updated,
          authors: [origin + "/about/"],
        }
      : { ...shared, type: "website" },
    twitter: { card: "summary_large_image", title, description, images },
  };
}

/* Structured data, in the words of schema.org. Shown by components/json-ld.tsx. */
const publisher = { "@id": origin + "/#organization" };
export const organization = {
  "@type": "Organization",
  ...publisher,
  name: author,
  url: origin + "/",
  logo: origin + "/apple-icon.png",
};
export const website = {
  "@type": "WebSite",
  "@id": origin + "/#website",
  name: author,
  url: origin + "/",
  inLanguage: "en",
  publisher,
};
/* The tool on the homepage. Change the price of 0 when downloads cost money. */
export const webApplication = (description: string) => ({
  "@type": "WebApplication",
  "@id": origin + "/#app",
  name: author,
  url: origin + "/",
  description,
  applicationCategory: "UtilitiesApplication",
  operatingSystem: "Any",
  offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
  publisher,
});
export const blogPosting = (post: Entry) => {
  const url = `${origin}/posts/${post.slug}/`;
  return {
    "@type": "BlogPosting",
    headline: post.title,
    description: post.description,
    url,
    mainEntityOfPage: url,
    image: post.image ? origin + post.image : share(`/posts/${post.slug}/`).url,
    datePublished: post.date,
    dateModified: post.updated ?? post.date,
    inLanguage: "en",
    author: publisher,
    publisher,
  };
};
/* The way to a page from the homepage, as names and addresses. */
export const breadcrumbs = (...trail: [name: string, path: string][]) => ({
  "@type": "BreadcrumbList",
  itemListElement: [["Home", "/"], ...trail].map(([name, path], i) => ({
    "@type": "ListItem",
    position: i + 1,
    name,
    item: origin + path,
  })),
});
