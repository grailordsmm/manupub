import type { ReactNode } from "react";
import {
  BookOpen,
  CircleSlash,
  Eye,
  LayoutTemplate,
  PenLine,
  RefreshCw,
  Repeat,
  Tag,
  Type,
  UserCheck,
} from "lucide-react";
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

export const metadata = {
  title: "Terms of Service | BookHiiv",
  description:
    "The rules for using BookHiiv, in plain language. Your book stays yours, you check it before you publish, and you see any price before you pay.",
};

/* Change the date with the text. */
const updated = ["2026-12-29", "December 29, 2026"];

const points = [
  [PenLine, "Your book stays yours", "You keep all your rights"],
  [Eye, "Check before you publish", "Conversion can make mistakes"],
  [Tag, "See any price first", "Preview your book before you pay"],
  [Repeat, "No subscription", "Each payment covers one eBook"],
] as const;

const privacyPolicy = (
  <a href="/privacy/" className={link}>
    Privacy Policy
  </a>
);

const list = (items: string[]): ReactNode => (
  <ul className="list-disc space-y-2 pl-5">
    {items.map((item) => (
      <li key={item}>{item}</li>
    ))}
  </ul>
);

const about: Topic = {
  id: "about",
  title: "About These Terms",
  rows: [
    [
      "Who we are",
      "BookHiiv is run by BookHiiv LLC. In these terms, “we” and “us” mean BookHiiv LLC, and “you” means the person using BookHiiv.",
    ],
    [
      "Your agreement",
      "By using BookHiiv, you agree to these terms. If you don’t agree, please don’t use it.",
    ],
    [
      "Using it for others",
      "If you use it for a company or another author, you confirm that you’re allowed to accept these terms for them.",
    ],
    [
      "Your privacy",
      <>
        Our {privacyPolicy} explains how we handle your files and information.
      </>,
    ],
  ],
};

const service: Cards = [
  [
    BookOpen,
    "What BookHiiv Does",
    "BookHiiv turns Word documents and PDFs into EPUB eBooks. It can also check, repair or restyle an EPUB you already have. You can preview your book before you download it, and you don’t need an account.",
  ],
  [
    CircleSlash,
    "What It Doesn’t Do",
    "BookHiiv is a formatting tool. We don’t publish or distribute your book, supply an ISBN or register your copyright.",
  ],
  [
    UserCheck,
    "Who Can Use It",
    "BookHiiv isn’t meant for children under 13. If you’re under the age of legal adulthood where you live, a parent or guardian must agree to these terms for you and make any purchase.",
  ],
  [
    RefreshCw,
    "Changes and Interruptions",
    "We may add, change or remove features, and BookHiiv may sometimes be unavailable. If we close BookHiiv, or a problem on our side stops you from getting something you paid for, we’ll deliver it or refund you.",
  ],
  [
    LayoutTemplate,
    "Templates",
    "You may use our templates in the eBooks you make here, including books you sell. You don’t need to credit us. Please don’t extract the templates to sell or share them as templates.",
  ],
  [
    Type,
    "Fonts and Our Brand",
    "The fonts belong to their owners and come with their own licenses, which still apply if you take a font out of your eBook and use it elsewhere. BookHiiv’s name, logo, website and software belong to us or our licensors.",
  ],
];

const topics: Topic[] = [
  {
    id: "your-book",
    title: "Your Book Stays Yours",
    rows: [
      [
        "Your rights",
        "You keep all your rights to your manuscript, your cover and your finished eBook. You can publish and sell the eBook anywhere, and we don’t take royalties.",
      ],
      [
        "What you let us do",
        "You give us permission to copy, process, convert and display your files only to provide the service you ask for. This permission ends when we delete the files.",
      ],
      [
        "What we never do",
        "We don’t publish or sell your book, or use it to train AI models.",
      ],
    ],
  },
  {
    id: "uploads",
    title: "What You Can Upload",
    rows: [
      [
        "Your own work",
        "Upload only work that you wrote or have permission to use. This includes the text, pictures, cover and any fonts inside the file.",
      ],
      [
        "Don’t use BookHiiv to",
        list([
          "Convert a book that infringes someone’s copyright or other rights",
          "Get around a password, copy protection or DRM",
          "Process anything illegal, including sexual content involving minors",
          "Upload malware or a file made to damage our systems",
          "Get around usage limits, the human check or payment",
          "Send automated or bulk requests without our written permission",
          "Break into, overload or test the security of the service without our written permission",
          "Copy or resell BookHiiv as your own service",
        ]),
      ],
      [
        "If someone breaks these rules",
        "We may block requests, stop a conversion or refuse service if someone breaks these rules or puts BookHiiv or other people at risk.",
      ],
      ["Security problems", <>To report one, email {securityEmail}.</>],
    ],
  },
  {
    id: "check",
    title: "Check Your Book Before You Publish",
    rows: [
      [
        "Read the whole eBook",
        "Conversion is automatic and can make mistakes. Read the whole eBook before you publish or share it, especially if it has scanned pages, tables, footnotes or an unusual layout.",
      ],
      [
        "The preview is a guide",
        "Your book may look different on a Kindle, an iPad or another reading app.",
      ],
      [
        "Our checks have limits",
        "They look for technical problems and possible missing text, but they can’t find every error.",
      ],
      [
        "Stores decide for themselves",
        "We can’t promise that a store will accept your book or that it will sell.",
      ],
    ],
  },
  {
    id: "files",
    title: "Save Your Files",
    rows: [
      [
        "Keep your copies",
        "Keep your original manuscript, and save your eBook as soon as it’s ready. BookHiiv isn’t a storage or backup service.",
      ],
      [
        "How long we keep files",
        <>
          We keep files only for a short time, as our {privacyPolicy} explains.
        </>,
      ],
      [
        "Opening your book",
        "While we still have your book, only the browser you used can open it, and clearing your cookies ends your access.",
      ],
      [
        "Deleted books",
        "We can’t recover a deleted book, even if you paid for it.",
      ],
    ],
  },
  {
    id: "prices",
    title: "Prices and Payment",
    rows: [
      [
        "Before you pay",
        "If a download has a price, you’ll see it before you pay. You can convert and preview your book first, so please check the preview before you buy.",
      ],
      [
        "What you pay for",
        "Each payment covers one finished eBook. It isn’t a subscription and doesn’t renew. We’ll show how long you can download the book before you pay. A new conversion after that may need a new payment.",
      ],
      [
        "Who takes payment",
        <>
          <a href="https://www.creem.io" className={link}>
            Creem
          </a>{" "}
          sells downloads as our merchant of record. Creem takes your payment,
          handles any sales tax and sends your invoice, and its name may appear
          on your statement. Its{" "}
          <a href="https://www.creem.io/buyer-terms" className={link}>
            buyer terms
          </a>{" "}
          also apply to your purchase.
        </>,
      ],
      [
        "Price changes",
        "We may change our prices, but a change never affects a purchase you’ve already made.",
      ],
    ],
  },
  {
    id: "refunds",
    title: "Refunds",
    rows: [
      [
        "Email us within 14 days of paying if",
        list([
          "A problem on our side stopped you from downloading your eBook",
          "The file won’t open in reading apps that support EPUB",
          "The eBook has a serious conversion error that the preview didn’t show",
          "You were charged twice for the same book",
        ]),
      ],
      [
        "How to ask",
        <>
          Email {contactEmail}. Tell us what went wrong and include your Creem
          order number. We’ll try to fix the problem first. If we can’t fix it
          within a reasonable time, we’ll refund you in full through Creem.
        </>,
      ],
      [
        "What we don’t usually refund",
        "We don’t usually give refunds because you changed your mind after downloading, a store turned down your book, or the problem was already visible in the preview or in your original file.",
      ],
      [
        "Your legal rights",
        "If you live in the European Union, the EFTA countries or the United Kingdom, you may have 14 days to cancel an online purchase. If you agree at checkout to get your download right away, you may lose that right. Nothing here limits refund rights that the law gives you.",
      ],
    ],
  },
  {
    id: "services",
    title: "Custom Fixes and Other Services",
    rows: [
      [
        "What you can ask for",
        "You can ask us to fix or format your book by hand, or to help you market it.",
      ],
      [
        "Our agreement",
        "We’ll agree on the work, price, timing, number of changes and refund terms with you in writing before we start. If that agreement differs from these terms, the agreement applies to that work.",
      ],
      [
        "Who opens your file",
        "A person will open your file only if you agree to this.",
      ],
      [
        "Marketing results",
        "We can’t promise sales, reviews or rankings from marketing work.",
      ],
    ],
  },
  {
    id: "copyright",
    title: "Copyright Complaints",
    rows: [
      [
        "How to complain",
        <>
          If you believe someone used BookHiiv to infringe your copyright, email{" "}
          {contactEmail}.
        </>,
      ],
      [
        "What to include",
        list([
          "Your name and contact details",
          "The work you believe was copied",
          "What you want us to look at, with enough detail to find it",
          "A statement that you believe in good faith that the use isn’t allowed",
          "A statement that your information is accurate and that you own the work or may act for its owner",
          "Your signature, which can be your typed name",
        ]),
      ],
      [
        "What happens next",
        "We don’t host public copies of books and delete files quickly, so we may no longer have the file. We’ll review your complaint and act where we can.",
      ],
    ],
  },
  {
    id: "responsibility",
    title: "Our Responsibility to You",
    rows: [
      [
        "No guarantees",
        "We work to keep BookHiiv reliable, but we provide it “as is” and “as available.” As far as the law allows, we don’t promise that it will always work, be free of errors or suit a particular purpose.",
      ],
      [
        "Losses we don’t cover",
        "As far as the law allows, we aren’t responsible for indirect losses, or for lost profits, sales, royalties or data.",
      ],
      [
        "Our limit",
        "As far as the law allows, our total responsibility for a claim is limited to what you paid for the download or service it concerns.",
      ],
      [
        "What we can’t limit",
        "These limits don’t apply to fraud, to death or injury caused by our negligence, or to anything else the law doesn’t let us limit. You keep all the consumer rights you have where you live.",
      ],
    ],
  },
  {
    id: "your-responsibility",
    title: "Your Responsibility to Us",
    rows: [
      [
        "Business use",
        "If you use BookHiiv for business and someone makes a claim against us because of a file you uploaded or because you broke these terms, you agree to cover our reasonable costs from that claim, as far as the law allows.",
      ],
    ],
  },
  {
    id: "disputes",
    title: "Law and Disputes",
    rows: [
      [
        "Talk to us first",
        "Please email us first, so we can try to solve the problem together.",
      ],
      [
        "Law and courts",
        "If we can’t, the laws of the place where BookHiiv LLC is registered apply, and its courts will decide the dispute.",
      ],
      [
        "If you’re a consumer",
        "You keep the protections of the law where you live and may be able to use your local courts.",
      ],
      [
        "Payment disputes",
        "Creem’s buyer terms cover disputes with Creem about a payment.",
      ],
    ],
  },
  {
    id: "changes",
    title: "Changes to These Terms",
    rows: [
      [
        "Updates",
        "We may update these terms and will put the new date at the top. If a change is important, we’ll post a notice on BookHiiv before it takes effect.",
      ],
      [
        "Past purchases",
        "The terms in place when you paid still apply to that purchase.",
      ],
      [
        "If part can’t be enforced",
        "If a court finds that part of these terms can’t be enforced, the rest still applies.",
      ],
    ],
  },
  {
    id: "contact",
    title: "Contact Us",
    rows: [
      [
        "Email",
        <>
          Email {contactEmail} with questions about these terms, a refund or a
          copyright complaint. Please don’t attach your manuscript unless we’ve
          agreed to work on it.
        </>,
      ],
    ],
  },
];

export default function Terms() {
  return (
    <Site>
      <TrustHero
        title="Terms of Service"
        lead="The rules for using BookHiiv, in plain language."
        note={
          <>
            Last updated: <time dateTime={updated[0]}>{updated[1]}</time>
          </>
        }
        panel={<TrustPanel label="The main points" items={points} />}
      >
        <Button asChild size="lg" variant="outline">
          <a href="#refunds">See Refund Terms</a>
        </Button>
        <Button asChild size="lg" variant="outline">
          <a href="#contact">Contact Us</a>
        </Button>
      </TrustHero>
      <TrustTopic {...about} />
      <TrustCards title="Using BookHiiv" cards={service} />
      {topics.map((topic) => (
        <TrustTopic key={topic.id} {...topic} />
      ))}
    </Site>
  );
}
