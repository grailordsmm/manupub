import { cloneElement, useId, type ReactElement } from "react";
import { Field, FieldError, FieldLabel } from "@/components/ui/field";

/* Joins a label and an error to one text box or list. */
export function FormField({
  label,
  required = false,
  hintId,
  error,
  className,
  children,
}: {
  label: string;
  required?: boolean;
  hintId?: string;
  error?: string;
  className?: string;
  children: ReactElement<{
    id?: string;
    "aria-invalid"?: boolean;
    "aria-describedby"?: string;
  }>;
}) {
  const id = useId();
  return (
    <Field role={undefined} className={className}>
      {/* Names the field for screen readers. Only the box itself reacts to the
          pointer, not the row above it. */}
      <FieldLabel htmlFor={id} className="pointer-events-none">
        {label}
        {required && (
          <span
            aria-hidden="true"
            className="ml-auto font-normal text-muted-foreground"
          >
            Required
          </span>
        )}
      </FieldLabel>
      {cloneElement(children, {
        id,
        "aria-invalid": error ? true : undefined,
        "aria-describedby":
          [hintId, error && id + "error"].filter(Boolean).join(" ") ||
          undefined,
      })}
      {/* Read with the field, which takes focus, so it is not an alert. */}
      {error && (
        <FieldError role={undefined} id={id + "error"}>
          {error}
        </FieldError>
      )}
    </Field>
  );
}
