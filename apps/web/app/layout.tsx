import { GeistSans } from "geist/font/sans";
import { GeistMono } from "geist/font/mono";
import { themeScript } from "@/components/theme";
import "./style.css";
export const metadata = {
  title: "Free EPUB Converter and Formatter",
  description:
    "Format a manuscript or check an existing EPUB. Preview and download your book without signing up.",
};
export default function Layout({ children }: { children: React.ReactNode }) {
  return (
    // The script adds the class "dark" before React takes over.
    <html
      lang="en"
      // Next.js then opens other pages at the top without gliding.
      data-scroll-behavior="smooth"
      className={`${GeistSans.variable} ${GeistMono.variable}`}
      suppressHydrationWarning
    >
      <body>
        {/* First in the body, so it still runs before the page paints. In a
            head element of our own, React sometimes lost its place and drew
            the page again without the class. */}
        <script dangerouslySetInnerHTML={{ __html: themeScript }} />
        {children}
      </body>
    </html>
  );
}
