import { notFound } from "next/navigation";
import { Article } from "@/components/article";
import { Site } from "@/components/site";
import { entries, slugs } from "@/content";

type Props = { params: Promise<{ slug: string }> };
const find = async ({ params }: Props) => {
  const { slug } = await params;
  return entries("pages").find((entry) => entry.slug === slug) ?? notFound();
};
export const dynamicParams = false;
export const generateStaticParams = () => slugs("pages");
export async function generateMetadata(props: Props) {
  const { title, description } = await find(props);
  return { title: `${title} | BookHiiv`, description };
}
export default async function Page(props: Props) {
  return (
    <Site>
      <Article entry={await find(props)} />
    </Site>
  );
}
