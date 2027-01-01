import { notFound } from "next/navigation";
import { Article } from "@/components/article";
import { Guide } from "@/components/guide";
import { JsonLd } from "@/components/json-ld";
import { Site } from "@/components/site";
import { entries, slugs } from "@/content";
import { breadcrumbs, meta } from "@/seo";

type Props = { params: Promise<{ slug: string }> };
const find = async ({ params }: Props) => {
  const { slug } = await params;
  return entries("pages").find((entry) => entry.slug === slug) ?? notFound();
};
export const dynamicParams = false;
export const generateStaticParams = () => slugs("pages");
export async function generateMetadata(props: Props) {
  const { slug, title, searchTitle, description } = await find(props);
  return meta(`/${slug}/`, `${searchTitle ?? title} | Manupub`, description);
}
export default async function Page(props: Props) {
  const entry = await find(props);
  return (
    <Site>
      <JsonLd data={[breadcrumbs([entry.title, `/${entry.slug}/`])]} />
      {entry.guide ? <Guide entry={entry} /> : <Article entry={entry} />}
    </Site>
  );
}
