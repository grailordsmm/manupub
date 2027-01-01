import type { MetadataRoute } from "next";
import { origin } from "@/seo";

export const dynamic = "force-static";
/* Nothing is blocked. A crawler must open a page to see that it asks not to be
   listed, and the homepage needs /api to load fully. */
export default function robots(): MetadataRoute.Robots {
  return {
    rules: { userAgent: "*", allow: "/" },
    sitemap: origin + "/sitemap.xml",
  };
}
