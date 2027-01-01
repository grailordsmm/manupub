import {
  Bot,
  Bug,
  Clock,
  Code,
  Download,
  Eye,
  EyeOff,
  FileCheck,
  KeyRound,
  Lock,
  Scale,
  Server,
  ShieldCheck,
  Siren,
  SquareDashed,
  Trash2,
  Upload,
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
  "/security/",
  "Manuscript Security and File Deletion | Manupub",
  "See how Manupub protects your manuscript with encrypted transfers, isolated conversion and file deletion, and how to report a problem.",
);

/* Each statement must hold on the public server. See the public launch gate in
   specs/DEPLOYMENT.md before changing or publishing one. */
const groups: { title: string; cards: Cards }[] = [
  {
    title: "How We Protect Your Book",
    cards: [
      [
        Lock,
        "Encrypted Transfers",
        "HTTPS encrypts your manuscript on its way to us and your finished EPUB on its way back. We also tell browsers not to keep previews or downloads in their cache.",
      ],
      [
        Clock,
        "Storage and Deletion",
        "We keep files only while you work on your book. Our copy is deleted once your EPUB is sent to your browser. Idle drafts go after 10 minutes. If a deletion fails, our system tries again.",
      ],
      [
        SquareDashed,
        "Data Isolation",
        "Each book is converted in its own restricted process. It has no internet access, can’t reach other books and has strict limits on memory and running time. The process ends when the conversion does.",
      ],
      [
        KeyRound,
        "Private Access",
        "Each upload gets a random ID and a separate secret key, held in a protected cookie in your browser. Knowing the ID isn’t enough to open a book. Each download pass expires within a minute.",
      ],
      [
        FileCheck,
        "File Safety Checks",
        "We check each file’s type, size and structure before converting it. Packages with unsafe paths, hidden archives or an excessive unpacked size are rejected. Macros in Word files never run.",
      ],
      [
        Eye,
        "Protected Previews",
        "Your preview opens in a locked-down frame. It can’t load content from other websites, submit forms or read your Manupub cookies.",
      ],
      [
        Server,
        "Secure Hosting",
        "Our servers run at Hetzner in Falkenstein, Germany, and Ashburn, Virginia. The Falkenstein data center is covered by Hetzner’s ISO 27001 certificate.",
      ],
      [
        ShieldCheck,
        "Abuse Protection",
        "Cloudflare Turnstile checks that a person is uploading or sending a message. We also limit repeated uploads, conversions, downloads and messages, so heavy use by one visitor is less likely to slow others down.",
      ],
    ],
  },
  {
    title: "Our Privacy and Security Practices",
    cards: [
      [
        Bot,
        "No AI Training",
        "Your manuscript is never used to train AI models or sent to an outside AI provider. Chapter detection runs on our own servers.",
      ],
      [
        EyeOff,
        "Personal Information",
        "You don’t need an account. We ask for your email address only when you contact us. We don’t ask for your card number, and we don’t use ads or analytics. Book details you enter, such as the author name, are deleted with your book.",
      ],
      [
        Scale,
        "Privacy and GDPR",
        <>
          Laws such as the EU and UK GDPR may give you the right to see, correct
          or delete your personal information. Email {email} to make a request.
        </>,
      ],
      [
        Code,
        "Secure Development",
        "We use fixed versions of the software we depend on and run automated tests on key parts of the converter, including file deletion.",
      ],
      [
        Siren,
        "Incident Response",
        "If a security incident affects your information, we’ll work to contain it, fix the cause and give any notice the law requires.",
      ],
      [
        Bug,
        "Vulnerability Reporting",
        <>
          Found a weakness? Email {securityEmail}. We won’t take legal action
          over good-faith research that follows our{" "}
          <a href="#report" className={link}>
            reporting rules
          </a>
          .
        </>,
      ],
    ],
  },
];

/* What happens to a file, in order. The last stage is the one that matters. */
const stages = [
  [Upload, "Upload", "Encrypted on its way to us"],
  [SquareDashed, "Convert", "In its own process, without internet access"],
  [Download, "Deliver", "Sent to your open tab"],
  [Trash2, "Delete", "We delete our copy once yours is sent"],
] as const;

const topics: Topic[] = [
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
        "Download your EPUB before you close or reload the page. We can’t recover it for you. We leave uploaded books out of our backups.",
      ],
    ],
  },
  {
    id: "providers",
    title: "Cookies and Service Providers",
    rows: [
      [
        "Cookies",
        "We use three essential cookies to keep your book open and your session secure. They expire within 20 minutes unless you keep working. Cloudflare may add its own security cookie.",
      ],
      [
        "Hetzner",
        "Provides the servers that convert your book. They are located in Germany and the United States.",
      ],
      [
        "Cloudflare",
        "Carries all traffic to and from our servers, including your upload and finished EPUB. It also checks that a person is uploading or sending a message, using your IP address and technical details about your browser.",
      ],
      [
        "Resend",
        "Delivers messages from our contact form to our inbox. It never receives your uploaded book.",
      ],
    ],
  },
  {
    id: "privacy",
    title: "Your Privacy Rights",
    rows: [
      [
        "Your Information",
        <>
          Laws such as the EU and UK GDPR may give you the right to see, correct
          or delete your personal information, or to object to how it is used.
          Email {email} to make a request. Our{" "}
          <a href="/privacy/" className={link}>
            Privacy Policy
          </a>{" "}
          has the details.
        </>,
      ],
      [
        "Your Manuscript",
        "We don’t read manuscripts unless you email us yours for help, and Manupub has no staff page for viewing them. Because there are no accounts, we usually can’t link a past upload to you.",
      ],
      [
        "Certifications",
        "Manupub itself doesn’t currently hold an ISO 27001 certificate or a SOC 2 report.",
      ],
    ],
  },
  {
    id: "report",
    title: "Report a Problem",
    rows: [
      [
        "Security Problems",
        <>
          Email {securityEmail}. Tell us where the problem is and how to
          reproduce it.
        </>,
      ],
      [
        "While You Test",
        "Use your own test files, stop if you reach someone else’s information and don’t disrupt the service. Give us reasonable time to fix the problem before you publish it.",
      ],
      [
        "Our Promise",
        "We won’t take legal action over good-faith research that follows these rules.",
      ],
      [
        "Copyright and Illegal Content",
        <>
          Upload only work you own or have permission to convert. Report a
          concern to {email}.
        </>,
      ],
    ],
  },
];

export default function Security() {
  return (
    <Site>
      <TrustHero
        title="Security and Compliance"
        lead="Your manuscript is yours. We use it to make your eBook, then delete our copy."
        panel={
          <TrustPanel label="What happens to your file" items={stages} steps />
        }
      >
        <Button asChild size="lg" variant="outline">
          <a href="#deletion">See Deletion Times</a>
        </Button>
        <Button asChild size="lg" variant="outline">
          <a href="#report">Report a Problem</a>
        </Button>
      </TrustHero>
      {groups.map((group) => (
        <TrustCards key={group.title} {...group} />
      ))}
      {topics.map((topic) => (
        <TrustTopic key={topic.id} {...topic} />
      ))}
    </Site>
  );
}
