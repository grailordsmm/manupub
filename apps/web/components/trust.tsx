import type { ReactNode } from "react";
import type { LucideIcon } from "lucide-react";

/* The layout shared by the about, contact and security pages, the privacy
   policy and the terms. */

const cell = "px-4 py-8 sm:px-8 sm:py-10";
const heading = "type-title";

export const link =
  "text-foreground underline decoration-border-hover underline-offset-4 transition-colors hover:decoration-foreground";
export const email = (
  <a href="mailto:privacy@manupub.com" className={link}>
    privacy@manupub.com
  </a>
);
export const contactEmail = (
  <a href="mailto:contact@manupub.com" className={link}>
    contact@manupub.com
  </a>
);
export const securityEmail = (
  <a href="mailto:security@manupub.com" className={link}>
    security@manupub.com
  </a>
);

export const list = (items: string[]): ReactNode => (
  <ul className="list-disc space-y-2 pl-5">
    {items.map((item) => (
      <li key={item}>{item}</li>
    ))}
  </ul>
);

/* The split opening. The children are the buttons. */
export function TrustHero({
  title,
  lead,
  note,
  panel,
  children,
}: {
  title: string;
  lead: string;
  note?: ReactNode;
  panel: ReactNode;
  children: ReactNode;
}) {
  return (
    <header className="grid divide-y divide-border md:grid-cols-[1fr_21rem] md:divide-x md:divide-y-0 lg:grid-cols-3">
      <div className="flex min-w-0 flex-col justify-center px-4 py-8 sm:px-8 sm:py-10 lg:col-span-2 lg:py-14">
        <h1 tabIndex={-1} className="type-display">
          {title}
        </h1>
        <p className="mt-4 max-w-[34rem] wrap-anywhere type-lead text-muted-foreground lg:mt-5">
          {lead}
        </p>
        {note && <p className="mt-4 text-sm text-muted-foreground">{note}</p>}
        <div className="mt-7 flex flex-wrap gap-3">{children}</div>
      </div>
      <div className="flex items-center bg-stage px-4 py-8 sm:px-8 lg:px-5">
        {panel}
      </div>
    </header>
  );
}

/* The white card beside the title. With steps, a line joins the items and the
   last one stands out. */
export function TrustPanel({
  label,
  items,
  steps = false,
}: {
  label: string;
  items: readonly (readonly [LucideIcon, string, string])[];
  steps?: boolean;
}) {
  const List = steps ? "ol" : "ul";
  return (
    <List
      aria-label={label}
      className="mx-auto w-full max-w-80 rounded-lg bg-card px-5 py-6 shadow-small"
    >
      {items.map(([Icon, name, text], i) => {
        const last = i === items.length - 1;
        return (
          <li key={name} className="relative flex gap-4 pb-6 last:pb-0">
            {steps && !last && (
              <span
                aria-hidden="true"
                className="absolute top-9 bottom-0 left-[17.5px] w-px bg-border-hover"
              />
            )}
            <span
              aria-hidden="true"
              className={
                "flex size-9 shrink-0 items-center justify-center rounded-full border " +
                (steps && last
                  ? "border-primary bg-primary text-primary-foreground"
                  : "border-border-hover bg-card")
              }
            >
              <Icon size={16} />
            </span>
            <div className="min-w-0 pt-0.5">
              <p className="type-label">{name}</p>
              <p className="text-sm text-muted-foreground">{text}</p>
            </div>
          </li>
        );
      })}
    </List>
  );
}

export type Cards = [LucideIcon, string, ReactNode][];

export function TrustCards({
  id,
  title,
  cards,
}: {
  id?: string;
  title: string;
  cards: Cards;
}) {
  return (
    <section id={id} className="scroll-mt-6">
      <h2 className={cell + " " + heading}>{title}</h2>
      {/* The gaps show the background as the lines between cells. */}
      <ul className="grid gap-px border-t bg-border md:grid-cols-2">
        {cards.map(([Icon, name, text]) => (
          <li key={name} className={cell + " bg-muted"}>
            <h3 className="flex gap-2 type-label">
              <Icon
                size={18}
                className="mt-[3px] shrink-0 text-muted-foreground"
                aria-hidden="true"
              />
              {name}
            </h3>
            <p className="mt-2 text-muted-foreground">{text}</p>
          </li>
        ))}
      </ul>
    </section>
  );
}

export type Topic = { id: string; title: string; rows: [string, ReactNode][] };

/* A heading beside its rows, each a term and its answer. */
export function TrustTopic({ id, title, rows }: Topic) {
  return (
    <section
      id={id}
      className="grid scroll-mt-6 divide-y divide-border md:grid-cols-3 md:divide-x md:divide-y-0"
    >
      <h2 className={"px-4 py-8 sm:px-8 md:py-6 " + heading}>{title}</h2>
      <dl className="divide-y divide-border md:col-span-2">
        {rows.map(([term, text]) => (
          <div
            key={term}
            className="grid gap-1 px-4 py-6 sm:grid-cols-[12rem_1fr] sm:gap-6 sm:px-8 md:py-8"
          >
            <dt className="type-label">{term}</dt>
            <dd className="min-w-0 text-muted-foreground">{text}</dd>
          </div>
        ))}
      </dl>
    </section>
  );
}
