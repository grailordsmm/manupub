"use client";

import { useEffect, useRef, useState, type FormEvent } from "react";
import { CircleCheck, Send } from "lucide-react";
import { request } from "@/app/api";
import { Challenge } from "@/app/challenge";
import { FormField } from "@/components/form-field";
import { contactEmail } from "@/components/trust";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import {
  NativeSelect,
  NativeSelectOption,
} from "@/components/ui/native-select";
import { Spinner } from "@/components/ui/spinner";
import { Textarea } from "@/components/ui/textarea";

type Status = {
  available: boolean;
  siteKey: string | null;
  browserToken: string | null;
  csrfToken: string;
};
type Name = "name" | "email" | "topic" | "message";

const topics = [
  ["fix", "Fix My EPUB"],
  ["customize", "Customize My EPUB"],
  ["marketing", "Book Marketing"],
  ["other", "Something Else"],
];
const missing: Record<Name, string> = {
  name: "Enter your name.",
  email: "Enter your email address.",
  topic: "Choose what you need.",
  message: "Write your message.",
};

export function ContactForm() {
  // Undefined until the server answers, and null when it cannot be reached.
  const [status, setStatus] = useState<Status | null>();
  const [started, setStarted] = useState(false);
  const [proof, setProof] = useState("");
  const [attempt, setAttempt] = useState(0);
  const [errors, setErrors] = useState<Partial<Record<Name, string>>>({});
  const [failure, setFailure] = useState("");
  const [busy, setBusy] = useState(false);
  const [sentTo, setSentTo] = useState("");
  const done = useRef<HTMLHeadingElement>(null);
  const failed = useRef<HTMLParagraphElement>(null);

  useEffect(() => {
    request<Status>("contact").then(setStatus, () => setStatus(null));
  }, []);
  useEffect(() => {
    if (sentTo) done.current?.focus();
  }, [sentTo]);
  // Sending disables the form, which drops focus, so move it to the reason.
  useEffect(() => {
    if (failure) failed.current?.focus();
  }, [failure]);

  const closed = status === null || status?.available === false;

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    const form = event.currentTarget;
    // Only these fields. Turnstile adds its own hidden input to the form, and
    // the API refuses fields it does not know.
    const fields = new FormData(form);
    const data = Object.fromEntries(
      (Object.keys(missing) as Name[]).map((name) => [
        name,
        String(fields.get(name) ?? "").trim(),
      ]),
    ) as Record<Name, string>;
    const found: Partial<Record<Name, string>> = {};
    for (const name of Object.keys(missing) as Name[])
      if (!data[name]) found[name] = missing[name];
    if (
      data.email &&
      !/^[^\s@<>(),;:"\\]+@[^\s@<>(),;:"\\]+\.[^\s@<>(),;:"\\]+$/.test(
        data.email,
      )
    )
      found.email = "Enter a full email address, such as name@example.com.";
    setErrors(found);
    setFailure("");
    const first = Object.keys(found)[0];
    if (first) {
      (form.elements.namedItem(first) as HTMLElement).focus();
      return;
    }
    setBusy(true);
    try {
      // Writing can outlast the session cookie, so ask for a current one.
      const live = await request<Status>("contact");
      await request("contact", {
        ...data,
        turnstileToken: live.siteKey ? proof : live.browserToken || "",
      });
      setSentTo(data.email);
    } catch (e) {
      setFailure((e as Error).message);
      // A verification answer works only once.
      setAttempt((n) => n + 1);
    } finally {
      setBusy(false);
    }
  }

  if (sentTo)
    return (
      <div>
        <h3
          ref={done}
          tabIndex={-1}
          className="flex items-center gap-2 type-label"
        >
          <CircleCheck
            size={18}
            className="shrink-0 text-success"
            aria-hidden="true"
          />
          Message Sent
        </h3>
        <p className="mt-2 wrap-anywhere text-muted-foreground">
          We’ll reply to {sentTo}.
        </p>
      </div>
    );

  return (
    <form noValidate onSubmit={submit} onFocus={() => setStarted(true)}>
      {closed && (
        <p role="status" className="mb-6 text-muted-foreground">
          The form isn’t available right now. Email {contactEmail} instead.
        </p>
      )}
      <fieldset
        disabled={closed || busy}
        className="grid min-w-0 gap-5 sm:grid-cols-2"
      >
        <FormField label="Name" required error={errors.name}>
          <Input name="name" autoComplete="name" maxLength={100} required />
        </FormField>
        <FormField label="Email" required error={errors.email}>
          <Input
            name="email"
            type="email"
            autoComplete="email"
            maxLength={254}
            required
          />
        </FormField>
        <FormField
          label="What Do You Need?"
          required
          error={errors.topic}
          className="sm:col-span-2"
        >
          <NativeSelect name="topic" defaultValue="" required>
            <NativeSelectOption value="" disabled>
              Choose One
            </NativeSelectOption>
            {topics.map(([value, label]) => (
              <NativeSelectOption key={value} value={value}>
                {label}
              </NativeSelectOption>
            ))}
          </NativeSelect>
        </FormField>
        <FormField
          label="Message"
          required
          hintId="messageHelp"
          error={errors.message}
          className="sm:col-span-2"
        >
          <Textarea name="message" maxLength={5000} required />
        </FormField>
      </fieldset>
      <p id="messageHelp" className="mt-2 text-sm text-muted-foreground">
        The form can’t take files. If we need your EPUB, we’ll ask for it when
        we reply.
      </p>
      {started && status?.available && status.siteKey && (
        <div className="mt-5 text-sm">
          <Challenge
            key={attempt}
            siteKey={status.siteKey}
            action="contact"
            task="send your message"
            onToken={setProof}
          />
        </div>
      )}
      {failure && (
        <p ref={failed} tabIndex={-1} className="mt-5 text-sm text-destructive">
          {failure}
        </p>
      )}
      <Button
        type="submit"
        className="mt-5"
        disabled={!status?.available || busy || (!!status.siteKey && !proof)}
      >
        {busy ? (
          <Spinner
            role={undefined}
            aria-label={undefined}
            aria-hidden="true"
            className="size-4"
          />
        ) : (
          <Send />
        )}
        {busy ? "Sending" : "Send Message"}
      </Button>
    </form>
  );
}
