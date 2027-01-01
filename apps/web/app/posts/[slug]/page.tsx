import { notFound } from "next/navigation";
import { Article } from "@/components/article";
import { JsonLd } from "@/components/json-ld";
import { Site } from "@/components/site";
import { entries, slugs } from "@/content";
import { blogPosting, breadcrumbs, meta, organization } from "@/seo";

type Props = { params: Promise<{ slug: string }> };
const find = async ({ params }: Props) => {
  const { slug } = await params;
  return entries("posts").find((entry) => entry.slug === slug) ?? notFound();
};
export const dynamicParams = false;
export const generateStaticParams = () => slugs("posts");
export async function generateMetadata(props: Props) {
  const post = await find(props);
  return meta(
    `/posts/${post.slug}/`,
    `${post.title} | Manupub`,
    post.description,
    post,
  );
}
export default async function Post(props: Props) {
  const post = await find(props);
  return (
    <Site>
      <JsonLd
        data={[
          organization,
          blogPosting(post),
          breadcrumbs(
            ["Blog", "/posts/"],
            [post.title, `/posts/${post.slug}/`],
          ),
        ]}
      />
      <Article entry={post} />
    </Site>
  );
}
