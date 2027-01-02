"use client";

import {
  createContext,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { TrustHero } from "@/components/trust";
import { Button } from "@/components/ui/button";

const Sent = createContext<(email: string) => void>(() => {});

/* The form calls this with the reply address once its message is sent. */
export const useSent = () => useContext(Sent);

/* The contact page, which a thank-you replaces after a message is sent. */
export function ContactView({
  panel,
  children,
}: {
  panel: ReactNode;
  children: ReactNode;
}) {
  const [sentTo, setSentTo] = useState("");
  const thanks = useRef<HTMLDivElement>(null);
  const again = useRef(false);

  useEffect(() => {
    if (sentTo) {
      // The page is now much shorter, so start at its top.
      window.scrollTo({ top: 0, behavior: "instant" });
      thanks.current?.querySelector("h1")?.focus({ preventScroll: true });
    } else if (again.current) {
      again.current = false;
      const section = document.getElementById("message");
      section?.scrollIntoView({ behavior: "instant" });
      section?.querySelector("h2")?.focus({ preventScroll: true });
    }
  }, [sentTo]);

  if (!sentTo) return <Sent value={setSentTo}>{children}</Sent>;

  return (
    <div ref={thanks}>
      <TrustHero
        title="Thank You"
        lead={`Your message is in our inbox. We’ll read it and send our reply to ${sentTo}. If that address is wrong, send your message again.`}
        panel={panel}
      >
        <Button
          size="lg"
          variant="outline"
          onClick={() => {
            again.current = true;
            setSentTo("");
          }}
        >
          Send Another Message
        </Button>
      </TrustHero>
    </div>
  );
}
