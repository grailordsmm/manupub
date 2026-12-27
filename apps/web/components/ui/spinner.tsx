import { cn } from "cn";
import { LoaderIcon } from "lucide-react";

function Spinner({ className, ...props }: React.ComponentProps<"svg">) {
  return (
    <LoaderIcon
      role="status"
      aria-label="Loading"
      className={cn(
        "size-4 animate-spin text-disabled-foreground [animation-timing-function:steps(8)] motion-reduce:animate-none",
        className,
      )}
      {...props}
    />
  );
}

export { Spinner };
