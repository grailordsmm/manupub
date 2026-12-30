import type { ReactNode } from "react";
import {
  BookOpen,
  Bot,
  EyeOff,
  FileText,
  Mail,
  Network,
  PenLine,
  ShieldCheck,
  Tag,
  UserX,
} from "lucide-react";
import { Site } from "@/components/site";
import {
  TrustCards,
  TrustHero,
  TrustPanel,
  TrustTopic,
  email,
  link,
  securityEmail,
  type Cards,
  type Topic,
} from "@/components/trust";
import { Button } from "@/components/ui/button";

export const metadata = {
  title: "Privacy Policy | BookHiiv",
  description:
    "See what information BookHiiv uses, why we use it, when we delete it and what choices you have.",
};

/* Describes the service without payments. content/pages/privacy-with-payments.md
   holds the draft for the day payments launch. Change the date with the text. */
const updated = ["2026-12-28", "December 28, 2026"];

const promises = [
  [UserX, "No account", "Convert your book without signing up"],
  [EyeOff, "No ads or analytics", "Only essential cookies"],
  [Bot, "No AI training", "Your book never trains AI models"],
  [Tag, "Never sold", "We don’t sell or rent your information"],
] as const;

const kept = (why: string, time: string): ReactNode => (
  <>
    {why}
    <span className="mt-2 block text-foreground">{time}</span>
  </>
);

const information: Cards = [
  [
    FileText,
    "Your File and Cover",
    kept(
      "We use your manuscript or EPUB, and any cover you add, to check, convert and preview your book.",
      "Deleted on the schedule below.",
    ),
  ],
  [
    BookOpen,
    "Book Details",
    kept(
      "We add details such as the title, author, publisher and ISBN to your EPUB.",
      "Deleted with your book.",
    ),
  ],
  [
    PenLine,
    "Pages You Write",
    kept(
      "We add your text, such as a dedication or author biography, to your EPUB.",
      "Deleted with your book.",
    ),
  ],
  [
    Network,
    "Your IP Address",
    kept(
      "We use it to limit repeated requests and prevent abuse.",
      "We store a scrambled version for 1 minute.",
    ),
  ],
  [
    ShieldCheck,
    "Human Check",
    kept(
      "We use the result to confirm that a person is uploading.",
      "Checked once and not stored.",
    ),
  ],
  [
    Mail,
    "Emails You Send Us",
    kept(
      "We use your address and message to reply and deal with your request.",
      "Kept as long as we need them for that request.",
    ),
  ],
];

const topics: Topic[] = [
  {
    id: "manuscript",
    title: "Your Manuscript",
    rows: [
      [
        "Who opens it",
        "Software on our servers opens your file to convert it. We don’t read manuscripts, and BookHiiv has no staff page for viewing them.",
      ],
      [
        "Who owns it",
        "You do. We don’t claim any rights to your book, and we don’t publish, share or sell it.",
      ],
      [
        "AI",
        "We don’t use your book to train AI models or send it to an outside AI provider.",
      ],
      [
        "Other people’s information",
        "Your book may include personal information, which we use only to make your eBook. Please don’t upload private information that you don’t have permission to share.",
      ],
    ],
  },
  {
    id: "deletion",
    title: "When We Delete Your Files",
    rows: [
      ["Your EPUB is ready", "As soon as it is sent to your open tab."],
      ["Your EPUB is ready, but the tab has closed", "After 1 minute."],
      ["You stop working on a draft", "After 10 minutes without activity."],
      ["You start over or cancel, or the conversion fails", "Right away."],
      [
        "Keep your copy",
        "Download your EPUB before you close or reload the page, because we can’t recover it. We leave uploaded books out of our backups.",
      ],
      [
        "What remains",
        "For about 10 minutes after deletion, we keep a small status record so your browser knows the book is gone. It doesn’t contain your text, title or filename.",
      ],
    ],
  },
  {
    id: "cookies",
    title: "Cookies",
    rows: [
      ["bh_session", "Proves that this browser can open your book."],
      ["bh_job", "Remembers which book is open."],
      ["bh_csrf", "Stops other websites from acting as you."],
      [
        "How long they last",
        "20 minutes, unless you keep working. If you clear them, you lose access to your draft, and our copy is still deleted on schedule.",
      ],
      [
        "Other cookies",
        "Cloudflare may add its own security cookie. We don’t use advertising or analytics cookies.",
      ],
    ],
  },
  {
    id: "companies",
    title: "Companies That Help Us",
    rows: [
      [
        "Hetzner",
        "Provides our servers in Falkenstein, Germany, and Ashburn, Virginia. Your book may be processed in either country, which may be different from where you live.",
      ],
      [
        "Cloudflare",
        <>
          Carries your upload and finished EPUB, and checks that a person is
          uploading, using your IP address and technical details about your
          browser. It also uses this check to improve how it detects bots, as
          its{" "}
          <a
            href="https://www.cloudflare.com/turnstile-privacy-policy/"
            className={link}
          >
            Turnstile privacy policy
          </a>{" "}
          explains.
        </>,
      ],
      [
        "Our email provider",
        "Carries your address, message and any attachments when you choose to email us.",
      ],
      [
        "Anyone else",
        "We share information only when the law requires it, or to protect someone’s safety or stop fraud or abuse. If BookHiiv changes owner, the promises in this policy still apply.",
      ],
    ],
  },
  {
    id: "choices",
    title: "Your Choices and Rights",
    rows: [
      ["Delete your book now", "Choose Start Over while you work on a draft."],
      [
        "See, correct or delete",
        <>
          Email {email} to ask about information we hold. You can also ask for a
          copy, or object to how we use it.
        </>,
      ],
      [
        "Finding your information",
        "Because there are no accounts, we usually can’t link an upload to you. We may ask for details that help us find your information.",
      ],
      [
        "Your local law",
        "The rights you have depend on where you live. You can also complain to your local privacy regulator.",
      ],
    ],
  },
  {
    id: "about",
    title: "About This Policy",
    rows: [
      [
        "Who we are",
        "BookHiiv is run by BookHiiv LLC. In this policy, “we” and “us” mean BookHiiv LLC.",
      ],
      [
        "Security",
        <>
          HTTPS encrypts your book on its way to us and back, but no online
          service can promise perfect security. Our{" "}
          <a href="/security/" className={link}>
            Security and Compliance page
          </a>{" "}
          explains our protections.
        </>,
      ],
      [
        "Children",
        "BookHiiv isn’t meant for children under 13, and we don’t knowingly collect their information. If you think a child has sent us some, email us and we’ll delete it.",
      ],
      [
        "Other websites",
        "BookHiiv may link to websites we don’t run. Their own privacy policies apply when you visit them.",
      ],
      [
        "Changes",
        "We’ll update this page and its date when our practices change. If a change is important, we’ll post a notice on BookHiiv before it takes effect.",
      ],
      [
        "Contact",
        <>
          Email {email} about your information, or {securityEmail} about a
          security problem. Please don’t attach your manuscript.
        </>,
      ],
    ],
  },
];

export default function Privacy() {
  return (
    <Site>
      <TrustHero
        title="Privacy Policy"
        lead="Your manuscript is yours. We use it to make your eBook, then delete our copy."
        note={
          <>
            Last updated: <time dateTime={updated[0]}>{updated[1]}</time>
          </>
        }
        panel={<TrustPanel label="Our privacy promises" items={promises} />}
      >
        <Button asChild size="lg" variant="outline">
          <a href="#deletion">See Deletion Times</a>
        </Button>
        <Button asChild size="lg" variant="outline">
          <a href="#choices">Your Choices</a>
        </Button>
      </TrustHero>
      <TrustCards title="Information We Use" cards={information} />
      {topics.map((topic) => (
        <TrustTopic key={topic.id} {...topic} />
      ))}
    </Site>
  );
}
