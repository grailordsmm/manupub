import { notFound } from "next/navigation";
import { Article } from "@/components/article";
import { Site } from "@/components/site";
import { entries, slugs } from "@/content";

type Props = { params: Promise<{ slug: string }> };
const find = async ({ params }: Props) => {
  const { slug } = await params;
  return entries("posts").find((entry) => entry.slug === slug) ?? notFound();
};
export const dynamicParams = false;
export const generateStaticParams = () => slugs("posts");
export async function generateMetadata(props: Props) {
  const { title, description } = await find(props);
  return { title: `${title} | BookHiiv`, description };
}
export default async function Post(props: Props) {
  return (
    <Site>
      <Article entry={await find(props)} />
    </Site>
  );
}
