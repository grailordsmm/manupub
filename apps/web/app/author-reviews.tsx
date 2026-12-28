import { useEffect, useState } from "react";
import { Star } from "lucide-react";

const samples = [
  {
    author: "Mira Ellison",
    book: "The Orchard at Low Tide",
    quote:
      "I’d been putting off formatting my novel for weeks. I dropped in my Word file and was reading the first chapter in minutes.",
    rating: 5,
  },
  {
    author: "Jonah Vale",
    book: "A Window on Alder Street",
    quote:
      "I tried three designs on the same chapter. Seeing my own words on the page made it easy to pick one.",
    rating: 5,
  },
  {
    author: "Celia Rowan",
    book: "The Last Ferry Home",
    quote:
      "I caught a missing chapter in the contents, fixed it, and checked the preview. I never had to leave the page.",
    rating: 5,
  },
];

export function AuthorReviews() {
  const [index, setIndex] = useState(0);

  function move(direction: number) {
    setIndex((i) => (i + direction + samples.length) % samples.length);
  }

  useEffect(() => {
    const timer = window.setInterval(() => move(1), 5000);
    return () => window.clearInterval(timer);
  }, []);

  return (
    <section
      aria-label="Sample Author Reviews"
      aria-roledescription="carousel"
      aria-keyshortcuts="ArrowLeft ArrowRight"
      tabIndex={0}
      className="grid py-10 text-center sm:py-16"
      onKeyDown={(event) => {
        if (event.key === "ArrowRight") move(1);
        if (event.key === "ArrowLeft") move(-1);
      }}
    >
      {/* Stack reviews so the height stays fixed during the crossfade. */}
      {samples.map(({ author, book, quote, rating }, i) => (
        <figure
          key={book}
          className="col-start-1 row-start-1 flex min-w-0 flex-col items-center justify-center px-5 transition-opacity duration-700 ease-in-out aria-hidden:pointer-events-none aria-hidden:opacity-0 aria-hidden:select-none sm:px-10"
          aria-hidden={i !== index}
        >
          <div
            role="img"
            aria-label={rating + " out of 5 stars"}
            className="flex gap-1"
          >
            {[1, 2, 3, 4, 5].map((star) => (
              <Star
                key={star}
                size={18}
                strokeWidth={1.5}
                fill={star <= rating ? "currentColor" : "none"}
                aria-hidden="true"
              />
            ))}
          </div>
          <blockquote className="my-6 max-w-[38rem] text-2xl leading-[1.15] tracking-[-0.035em] text-balance sm:text-3xl lg:max-w-[51rem] lg:text-[40px]">
            “{quote}”
          </blockquote>
          <figcaption className="flex flex-col items-center gap-1 text-sm sm:flex-row sm:gap-3">
            <span className="font-medium">{author}</span>
            <cite className="text-muted-foreground">{book}</cite>
          </figcaption>
        </figure>
      ))}
    </section>
  );
}
