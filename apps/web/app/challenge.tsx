import { useEffect, useRef, useState } from "react";

type Widget = {
  render: (node: HTMLElement, options: Record<string, unknown>) => string;
  remove: (id: string) => void;
};
declare global {
  interface Window {
    turnstile?: Widget;
  }
}

export function Challenge({
  siteKey,
  action = "upload",
  task = "upload your file",
  onToken,
}: {
  siteKey: string;
  /* The server accepts a token only for this action. */
  action?: string;
  /* Ends “Complete verification to”. */
  task?: string;
  onToken: (value: string) => void;
}) {
  const [hint, setHint] = useState(`Complete verification to ${task}.`);
  const node = useRef<HTMLDivElement>(null);
  useEffect(() => {
    let id: string | undefined;
    const script = document.createElement("script");
    const reset = () => onToken("");
    const render = () => {
      if (!node.current || !window.turnstile) return;
      id = window.turnstile.render(node.current, {
        sitekey: siteKey,
        action,
        size: "flexible",
        callback: (token: string) => {
          setHint("");
          onToken(token);
        },
        "expired-callback": () => {
          reset();
          setHint("Verification expired. Complete it again.");
        },
        "error-callback": () => {
          reset();
          setHint("Verification failed. Complete it again.");
        },
      });
    };
    if (window.turnstile) render();
    else {
      script.src =
        "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
      script.onload = render;
      script.onerror = () => {
        setHint(
          "We couldn’t load verification. Reload the page to try again.",
        );
      };
      document.head.append(script);
    }
    return () => {
      script.onload = null;
      script.remove();
      if (id) window.turnstile?.remove(id);
      reset();
    };
  }, [siteKey, action, onToken]);
  return (
    <>
      <p role="status">{hint}</p>
      <div ref={node} />
    </>
  );
}
