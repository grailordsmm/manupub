import {
  BookOpen,
  CalendarDays,
  CircleCheck,
  Globe,
  Mail,
  PanelTop,
  Search,
  Send,
  Tag,
  Workflow,
} from "lucide-react";
import { ContactForm } from "./form";
import { ContactView } from "./view";
import { Site } from "@/components/site";
import {
  TrustCards,
  TrustHero,
  TrustPanel,
  TrustTopic,
  link,
  list,
  type Cards,
  type Topic,
} from "@/components/trust";
import { Button } from "@/components/ui/button";
import { meta } from "@/seo";

export const metadata = meta(
  "/contact/",
  "EPUB Fix and Formatting Help | Contact Manupub",
  "Get help fixing or customizing your EPUB, or marketing your book. Faults from our conversion are fixed free, and paid work is priced first.",
);

const steps = [
  [Send, "Contact Us", "Tell us what you need in the form"],
  [Search, "We Review It", "We find the cause and what it takes to fix"],
  [Tag, "You Get a Reply", "A free fix, or a price for other work"],
  [CircleCheck, "You Decide", "Paid work starts only after you agree"],
] as const;

const epub: Topic = {
  id: "epub",
  title: "EPUB Fixes and Customization",
  rows: [
    [
      "Before You Contact Us",
      "Download your EPUB and keep a copy. Closing or reloading its tab removes the book, and we can’t recover it.",
    ],
    [
      "What We Can Do",
      list([
        "Formatting fixes, such as uneven spacing, wrong fonts, missing chapter breaks and misplaced images",
        "Table of contents and navigation fixes, such as missing chapters, wrong names and links that open the wrong page",
        "Changes to your chosen template’s styling, such as its fonts, text sizes, spacing and chapter headings",
      ]),
    ],
    [
      "Free Fixes",
      "If the problem comes from our template or conversion, we’ll fix it for free. This doesn’t cover changes made to the file after download, or mistakes that were already in your original file.",
    ],
    [
      "Other Changes",
      "We’ll reply with the work we suggest, the price and how long it should take. You can ask questions or say no before anything starts.",
    ],
    [
      "What to Send",
      list([
        "What you want fixed or changed, with the chapter where it happens",
        "The device or app you’re reading on, such as a Kindle or Apple Books",
        "The order number from your receipt, if you paid for the download",
        "Your EPUB, as you downloaded it, and a screenshot if something looks wrong. Send these once we reply.",
      ]),
    ],
    [
      "Your File",
      <>
        When you email us your EPUB, you agree that a person may open it to help
        you. We use it only for your request and delete it 30 days after we
        finish, unless you ask us to keep it longer. See our{" "}
        <a href="/privacy/#manuscript" className={link}>
          Privacy Policy
        </a>
        .
      </>,
    ],
  ],
};

/* Six cards fill the two columns. */
const marketing: Cards = [
  [
    PanelTop,
    "Book Landing Page",
    "One page to present and sell your book. It shows your cover, description and author bio, with buttons to the stores that carry it.",
  ],
  [
    Globe,
    "Author Website",
    "One home for you and all your books. Readers can learn about you, browse your titles and find out how to follow you.",
  ],
  [
    CalendarDays,
    "Social Media Management",
    "Planning, creating and scheduling posts. We agree on the topics and platforms with you, so your posts suit your book and your readers.",
  ],
  [
    Mail,
    "Email Marketing",
    "Newsletters and launch emails. Welcome new subscribers, keep readers interested between books and tell them when the next one is out.",
  ],
  [
    Workflow,
    "AI Marketing Automation",
    "AI tools set up to handle repetitive marketing tasks, such as scheduling content and sending follow-ups, so you have more time to write.",
  ],
  [
    BookOpen,
    "Tell Us About Your Book",
    "Use the form below. Include its genre, your readers, your goal, your budget and any launch date. We’ll reply with a suggestion and a price. We can’t promise sales, reviews or rankings.",
  ],
];

export default function Contact() {
  return (
    <Site>
      <ContactView
        panel={
          <TrustPanel label="What happens next" items={steps.slice(1)} steps />
        }
      >
        <TrustHero
          title="How Can We Help?"
          lead="Need your EPUB fixed or changed, or help finding readers? Tell us what you need."
          panel={<TrustPanel label="What happens next" items={steps} steps />}
        >
          <Button asChild size="lg" variant="outline">
            <a href="#message">Send a Message</a>
          </Button>
          <Button asChild size="lg" variant="outline">
            <a href="#marketing">See Marketing Services</a>
          </Button>
        </TrustHero>
        <TrustTopic {...epub} />
        <TrustCards
          id="marketing"
          title="Book Marketing Services"
          cards={marketing}
        />
        <section
          id="message"
          className="grid scroll-mt-6 divide-y divide-border md:grid-cols-3 md:divide-x md:divide-y-0"
        >
          <h2 tabIndex={-1} className="px-4 py-8 type-title sm:px-8 md:py-6">
            Send Us a Message
          </h2>
          <div className="px-4 py-8 sm:px-8 md:col-span-2">
            <ContactForm />
          </div>
        </section>
      </ContactView>
    </Site>
  );
}
