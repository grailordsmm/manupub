import {
  Download,
  Eye,
  ListChecks,
  Palette,
  PenLine,
  Trash2,
  Upload,
  UserRoundX,
} from "lucide-react";
import templates from "@/app/templates.json";
import { Site } from "@/components/site";
import {
  TrustCards,
  TrustHero,
  TrustPanel,
  TrustTopic,
  contactEmail,
  link,
  securityEmail,
  type Cards,
  type Topic,
} from "@/components/trust";
import { Button } from "@/components/ui/button";
import { meta } from "@/seo";

export const metadata = meta(
  "/about/",
  "About Manupub: eBook Formatting for Authors",
  "Manupub turns your manuscript into a clean, readable EPUB without rewriting your words. See how it works and what we stand by.",
);

const steps = [
  [Upload, "Upload", "A Word file, PDF or EPUB"],
  [Palette, "Format", "Pick a design or keep your own"],
  [Eye, "Preview", "Check your book before you convert"],
  [Download, "Download", "Get your finished EPUB"],
] as const;

const figures: [string, number | string][] = [
  [
    "Book Designs",
    templates.reduce((n, genre) => n + genre.templates.length, 0),
  ],
  ["Genres", templates.length],
  ["Largest File", "50 MB"],
  ["Accounts Needed", 0],
];

const story: Topic[] = [
  {
    id: "why",
    title: "Why We Built Manupub",
    rows: [
      [
        "Our Mission",
        "You’ve written the book. Formatting it shouldn’t be the hard part. Manupub helps authors and publishers turn a manuscript into a clean, readable eBook.",
      ],
      [
        "What We Do",
        "We find your chapters, build a table of contents, tidy the spacing and apply a design made for your genre. You can also check an EPUB you already have and fix common problems.",
      ],
    ],
  },
];

/* The logos are from Simple Icons 16.42.0 (CC0) and stay trademarks of their
   owners. List only what the running app uses. */
const stack = [
  ["Next.js", "Builds the pages", "nextdotjs"],
  ["Redis", "Keeps conversions in line", "redis"],
  ["Tailwind CSS", "Styles the site", "tailwindcss"],
  ["Python", "Runs our formatting engine", "python"],
];

/* Each statement must hold on the public server, like those on the security
   page. */
const values: Cards = [
  [
    PenLine,
    "Your Words Stay Yours",
    "Manupub formats your book. It doesn’t rewrite it, and you keep all your rights.",
  ],
  [
    ListChecks,
    "Honest Checks",
    "When we aren’t sure about something, we tell you, so you can decide. Always read your eBook through before you publish it.",
  ],
  [
    UserRoundX,
    "No Account",
    "Open the page and start. There is nothing to sign up for and no subscription.",
  ],
  [
    Trash2,
    "Files Don’t Linger",
    <>
      We keep your book only while you work on it, then delete our copy. See{" "}
      <a href="/security/#deletion" className={link}>
        when we delete files
      </a>
      .
    </>,
  ],
];

const contact: Topic = {
  id: "contact",
  title: "Get in Touch",
  rows: [
    [
      "Questions and Feedback",
      <>
        Email {contactEmail}. Tell us what you’re publishing and where you’re
        stuck.
      </>,
    ],
    ["Security Problems", <>Email {securityEmail}.</>],
    ["Company", "Manupub is run by Manupub LLC."],
  ],
};

export default function About() {
  return (
    <Site>
      <TrustHero
        title="About Manupub"
        lead="We turn manuscripts into eBooks, so authors can spend their time writing."
        panel={<TrustPanel label="How Manupub works" items={steps} steps />}
      >
        <Button asChild size="lg" variant="outline">
          <a href="/guide/">Formatting Guide</a>
        </Button>
        <Button asChild size="lg" variant="outline">
          <a href="/contact/">Contact Us</a>
        </Button>
      </TrustHero>
      {story.map((topic) => (
        <TrustTopic key={topic.id} {...topic} />
      ))}
      <section aria-label="Manupub in numbers">
        {/* The gaps show the background as the lines between cells. */}
        <dl className="grid grid-cols-2 gap-px bg-border md:grid-cols-4">
          {figures.map(([label, value]) => (
            <div
              key={label}
              className="flex flex-col-reverse bg-muted px-4 py-8 sm:px-8"
            >
              <dt className="text-sm text-muted-foreground">{label}</dt>
              <dd className="type-title tabular-nums">{value}</dd>
            </div>
          ))}
        </dl>
      </section>
      <TrustCards title="What We Stand By" cards={values} />
      <section id="stack" className="scroll-mt-6">
        <h2 className="px-4 pt-8 type-title sm:px-8 sm:pt-10">
          Our Tech Stack
        </h2>
        <ul className="grid grid-cols-2 gap-3 px-4 pt-6 pb-8 sm:gap-4 sm:px-8 sm:pb-10 md:grid-cols-4">
          {stack.map(([name, role, logo]) => (
            <li key={name} className="rounded-lg bg-card p-5 shadow-small">
              <img
                src={`/stack/${logo}.svg`}
                width={32}
                height={32}
                alt=""
                className="dark:invert"
              />
              <h3 className="mt-5 type-label">{name}</h3>
              <p className="mt-1 text-sm text-muted-foreground">{role}</p>
            </li>
          ))}
        </ul>
      </section>
      <TrustTopic {...contact} />
    </Site>
  );
}
