import { JsonLd } from "@/components/json-ld";
import { meta, organization, webApplication, website } from "@/seo";
import Home from "./home";

const description =
  "Turn a Word manuscript or PDF into an EPUB, or check and repair one you have. Preview your book before you download. No account needed.";

export const metadata = meta(
  "/",
  "Free DOCX to EPUB Converter and Formatter | Manupub",
  description,
);
export default function Page() {
  return (
    <>
      <JsonLd data={[organization, website, webApplication(description)]} />
      <Home />
    </>
  );
}
