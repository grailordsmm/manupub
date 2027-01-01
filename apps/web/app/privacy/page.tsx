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
import { meta } from "@/seo";

export const metadata = meta(
  "/privacy/",
  "Privacy Policy: How We Handle Your Manuscript | Manupub",
  "No account, ads or AI training on your book. See what information Manupub uses, when we delete your files and what choices you have.",
);

/* Describes the service without payments. content/pages/privacy-with-payments.md
   holds the draft for the day payments launch. Change the date with the text. */
const updated = ["2026-12-31", "December 31, 2026"];

const promises = [
  [UserX, "No Account", "Convert your book without signing up"],
  [EyeOff, "No Ads or Analytics", "Only essential cookies"],
  [Bot, "No AI Training", "Your book never trains AI models"],
  [Tag, "Never Sold", "We don’t sell or rent your information"],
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
      "We use the result to confirm that a person is uploading or sending a message.",
      "Checked once and not stored.",
    ),
  ],
  [
    Mail,
    "Messages You Send Us",
    kept(
      "When you email us or use our contact form, we use your name, email address, message and any files to reply and deal with your request.",
      "Messages are kept as long as we need them for that request. Files are deleted 30 days after we finish helping you.",
    ),
  ],
];

const topics: Topic[] = [
  {
    id: "manuscript",
    title: "Your Manuscript",
    rows: [
      [
        "Who Opens It",
        "Software on our servers opens your file to convert it. We don’t read manuscripts unless you ask us to work on yours, and Manupub has no staff page for viewing them.",
      ],
      [
        "If You Email It to Us",
        "A person may open your file to quote for the work, complete it and support you afterward. We delete it 30 days after we finish helping you, unless you ask us to keep it longer.",
      ],
      [
        "Who Owns It",
        "You do. We don’t claim any rights to your book, and we don’t publish, share or sell it.",
      ],
      [
        "AI",
        "We don’t use your book to train AI models or send it to an outside AI provider.",
      ],
      [
        "Other People’s Information",
        "Your book may include personal information, which we use only to make your eBook. Please don’t upload private information that you don’t have permission to share.",
      ],
    ],
  },
  {
    id: "deletion",
    title: "When We Delete Your Files",
    rows: [
      ["Your EPUB Is Ready", "As soon as it is sent to your open tab."],
      ["Your EPUB Is Ready, but the Tab Has Closed", "After 1 minute."],
      ["You Stop Working on a Draft", "After 10 minutes without activity."],
      ["You Start Over or Cancel, or the Conversion Fails", "Right away."],
      [
        "Keep Your Copy",
        "Download your EPUB before you close or reload the page, because we can’t recover it. We leave uploaded books out of our backups.",
      ],
      [
        "What Remains",
        "For about 10 minutes after deletion, we keep a small status record so your browser knows the book is gone. It doesn’t contain your text, title or filename.",
      ],
    ],
  },
  {
    id: "cookies",
    title: "Cookies",
    rows: [
      ["mp_session", "Proves that this browser can open your book."],
      ["mp_job", "Remembers which book is open."],
      ["mp_csrf", "Stops other websites from acting as you."],
      [
        "How Long They Last",
        "20 minutes, unless you keep working. If you clear them, you lose access to your draft, and our copy is still deleted on schedule.",
      ],
      [
        "Other Cookies",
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
          uploading or sending a message, using your IP address and technical
          details about your browser. It also uses this check to improve how it
          detects bots, as its{" "}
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
        "Resend",
        "Delivers messages from our contact form to our inbox. It handles your name, email address and message.",
      ],
      [
        "Our Email Provider",
        "Carries your address, message and any attachments when you contact us.",
      ],
      [
        "Anyone Else",
        "We share information only when the law requires it, or to protect someone’s safety or stop fraud or abuse. If Manupub changes owner, the promises in this policy still apply.",
      ],
    ],
  },
  {
    id: "choices",
    title: "Your Choices and Rights",
    rows: [
      ["Delete Your Book Now", "Choose Start Over while you work on a draft."],
      [
        "See, Correct or Delete",
        <>
          Email {email} to ask about information we hold. You can also ask for a
          copy, or object to how we use it.
        </>,
      ],
      [
        "Finding Your Information",
        "Because there are no accounts, we usually can’t link an upload to you. We may ask for details that help us find your information.",
      ],
      [
        "Your Local Law",
        "The rights you have depend on where you live. You can also complain to your local privacy regulator.",
      ],
    ],
  },
  {
    id: "about",
    title: "About This Policy",
    rows: [
      [
        "Who We Are",
        "Manupub is run by Manupub LLC. In this policy, “we” and “us” mean Manupub LLC.",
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
        "Manupub isn’t meant for children under 13, and we don’t knowingly collect their information. If you think a child has sent us some, email us and we’ll delete it.",
      ],
      [
        "Other Websites",
        "Manupub may link to websites we don’t run. Their own privacy policies apply when you visit them.",
      ],
      [
        "Changes",
        "We’ll update this page and its date when our practices change. If a change is important, we’ll post a notice on Manupub before it takes effect.",
      ],
      [
        "Contact",
        <>
          Email {email} about your information, or {securityEmail} about a
          security problem. Please don’t attach your manuscript to these.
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
