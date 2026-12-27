import { cn } from "cn";
import { Check } from "lucide-react";
import { Spinner } from "@/components/ui/spinner";

/* Names every stage, so a long wait still shows how far the work has come. */
export function Stages({ names, at }: { names: string[]; at: number }) {
  return (
    <ol className="-mx-(--pad) divide-y divide-border border-y border-border">
      {names.map((name, i) => (
        <li
          key={name}
          aria-current={i === at ? "step" : undefined}
          className={cn(
            "flex items-center gap-3 px-(--pad) py-3.5",
            i === at ? "font-medium text-foreground" : "text-muted-foreground",
          )}
        >
          <span className="grid size-5 shrink-0 place-items-center">
            {i < at ? (
              <Check
                aria-label="Done"
                className="size-4 text-success"
                strokeWidth={2.5}
              />
            ) : i === at ? (
              <Spinner
                role={undefined}
                aria-label={undefined}
                aria-hidden="true"
              />
            ) : (
              <span
                aria-hidden="true"
                className="size-1.5 rounded-full bg-border-hover"
              />
            )}
          </span>
          {name}
        </li>
      ))}
    </ol>
  );
}
