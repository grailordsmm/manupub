import { Site } from "@/components/site";
import { Tag } from "@/components/tag";
import { entries, formatDate } from "@/content";
import { meta } from "@/seo";

const description = "Guides to formatting manuscripts and publishing eBooks.";
export const metadata = meta(
  "/posts/",
  "eBook Formatting and EPUB Guides | Manupub",
  "Practical guides to preparing a Word manuscript, formatting your eBook and converting it to EPUB.",
);
export default function Posts() {
  const posts = entries("posts");
  return (
    <Site>
      <header className="px-4 py-8 sm:px-8 sm:py-10 lg:py-14">
        <h1 tabIndex={-1} className="type-display">
          Blog
        </h1>
        <p className="mt-4 max-w-[34rem] type-lead text-muted-foreground lg:mt-5">
          {description}
        </p>
      </header>
      {!posts.length && (
        <p className="px-4 py-8 text-muted-foreground sm:px-8">No posts yet.</p>
      )}
      {posts.map((post) => (
        <article
          key={post.slug}
          className="relative grid gap-4 px-4 py-8 transition-colors hover:bg-accent sm:px-8 md:grid-cols-3 md:gap-0 md:px-0"
        >
          <p className="flex min-h-7 flex-wrap items-center gap-3 self-start text-sm text-muted-foreground md:px-8">
            <time dateTime={post.date}>{formatDate(post.date)}</time>
            {post.category && <Tag>{post.category}</Tag>}
          </p>
          <div className="min-w-0 md:col-span-2 md:px-8">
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
