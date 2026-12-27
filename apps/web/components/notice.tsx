import { useEffect, useRef, useState, type ReactNode } from "react";
import { cn } from "cn";
import { CircleAlert, CircleCheck, X } from "lucide-react";
import { Alert } from "@/components/ui/alert";
import { Button } from "@/components/ui/button";

/* One message at the bottom of the window. Errors stay until dismissed. */
export function Notice({
  text,
  error = false,
  raised = false,
  onClose,
  children,
}: {
  text: string;
  error?: boolean;
  /* Clears the bar of buttons at the bottom of a step. */
  raised?: boolean;
  onClose: () => void;
  children?: ReactNode;
}) {
  const [held, hold] = useState(false);
  const close = useRef(onClose);
  close.current = onClose;
  useEffect(() => {
    if (!text || error || held) return;
    const timer = setTimeout(() => close.current(), 6000);
    return () => clearTimeout(timer);
  }, [text, error, held]);
  const Icon = error ? CircleAlert : CircleCheck;
  return (
    <div
      className={cn(
        "pointer-events-none fixed inset-x-4 z-10 flex justify-center",
        raised ? "bottom-28" : "bottom-4",
      )}
    >
      {/* The region is always present, so new text in it is announced. */}
      <div role={error ? "alert" : "status"} className="max-w-full">
        {text && (
          <Alert
            role={undefined}
            className={cn(
              "toast pointer-events-auto flex items-center gap-3 rounded-xl border-0 bg-popover py-2 pr-2 pl-4 shadow-menu",
            )}
            onPointerEnter={() => hold(true)}
            onPointerLeave={() => hold(false)}
            onFocus={() => hold(true)}
            onBlur={() => hold(false)}
          >
            <Icon
              aria-hidden="true"
              className={cn(
                "shrink-0 translate-y-0!",
                error ? "text-destructive!" : "text-success!",
              )}
            />
            <p className="min-w-0 py-1">{text}</p>
            {children}
            <Button
              type="button"
              variant="ghost"
              size="icon"
              aria-label="Dismiss Message"
              onClick={onClose}
            >
              <X />
            </Button>
          </Alert>
        )}
      </div>
    </div>
  );
}
