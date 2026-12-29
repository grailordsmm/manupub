import { useRef, type ReactNode } from "react";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/components/ui/alert-dialog";

export type Question = {
  title: string;
  body: string;
  action: string;
  cancel: string;
  offerDownload?: boolean;
  answer: (yes: boolean) => void;
};

/* Asks before anything is lost. Escape or a click outside counts as no. */
export function Confirm({
  question,
  busy,
  children,
}: {
  question: Question | null;
  busy: boolean;
  children?: ReactNode;
}) {
  // Keeps the words in place while the dialog fades out.
  const last = useRef(question);
  if (question) last.current = question;
  const shown = last.current;
  // Radix returns focus only to its own trigger, and this dialog has none.
  const opener = useRef<Element | null>(null);
  return (
    <AlertDialog
      open={!!question}
      onOpenChange={(open) => !open && question?.answer(false)}
    >
      {shown && (
        <AlertDialogContent
          onOverlayClick={() => question?.answer(false)}
          onOpenAutoFocus={(event) => {
            opener.current = document.activeElement;
            // Focus the dialog itself so neither answer looks chosen.
            event.preventDefault();
            (event.currentTarget as HTMLElement).focus();
          }}
          onCloseAutoFocus={() => {
            // Gone when the answer was yes. The page then moves focus itself.
            if (opener.current?.isConnected)
              (opener.current as HTMLElement).focus();
          }}
        >
          <AlertDialogHeader>
            <AlertDialogTitle>{shown.title}</AlertDialogTitle>
            <AlertDialogDescription>{shown.body}</AlertDialogDescription>
            {shown.offerDownload && children}
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>{shown.cancel}</AlertDialogCancel>
            <AlertDialogAction
              disabled={busy}
              onClick={() => question?.answer(true)}
            >
              {shown.action}
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      )}
    </AlertDialog>
  );
}
