import { cn } from "cn";

/* Each turn step moves one spoke on, so the spokes must differ to show it. */
function Spinner({ className, ...props }: React.ComponentProps<"svg">) {
  return (
    <svg
      role="status"
      aria-label="Loading"
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth={2}
      strokeLinecap="round"
      className={cn(
        "size-4 animate-spin text-muted-foreground [animation-timing-function:steps(8)] motion-reduce:animate-pulse motion-reduce:[animation-timing-function:ease-in-out]",
        className,
      )}
      {...props}
    >
      {Array.from({ length: 8 }, (_, i) => (
        <path
          key={i}
          d="M12 2v4"
          opacity={(i + 1) / 8}
          transform={`rotate(${i * 45} 12 12)`}
        />
      ))}
    </svg>
  );
}

export { Spinner };
