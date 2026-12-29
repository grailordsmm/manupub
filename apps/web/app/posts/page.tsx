import { Site } from "@/components/site";
import { Tag } from "@/components/tag";
import { entries, formatDate } from "@/content";

export const metadata = {
  title: "Blog | BookHiiv",
  description: "Guides to formatting manuscripts and publishing eBooks.",
};
export default function Posts() {
  const posts = entries("posts");
  return (
    <Site>
      <h1 tabIndex={-1} className="px-4 py-8 type-page-title sm:px-8 sm:py-10">
        Blog
      </h1>
      {!posts.length && (
        <p className="px-4 py-8 text-muted-foreground sm:px-8">No posts yet.</p>
      )}
      {posts.map((post) => (
        <article
          key={post.slug}
          className="relative grid gap-4 px-4 py-8 transition-colors hover:bg-accent sm:px-8 md:grid-cols-3 md:gap-8"
        >
          <p className="flex flex-wrap items-center gap-3 self-start text-sm text-muted-foreground">
            <time dateTime={post.date}>{formatDate(post.date)}</time>
            {post.category && <Tag>{post.category}</Tag>}
          </p>
          <div className="min-w-0 md:col-span-2">
            <h2 className="type-heading wrap-anywhere">
              {/* The link covers the whole row. */}
              <a
                href={`/posts/${post.slug}/`}
                className="after:absolute after:inset-0"
              >
                {post.title}
              </a>
            </h2>
            <p className="mt-2 text-muted-foreground">{post.description}</p>
          </div>
        </article>
      ))}
    </Site>
  );
}
