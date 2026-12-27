import {
  Accordion,
  AccordionContent,
  AccordionItem,
  AccordionTrigger,
} from "@/components/ui/accordion";
import { Tag } from "@/components/tag";

/* Minor advice, folded into one row that says how much there is. */
export function Notes({ title, items }: { title: string; items: string[] }) {
  if (!items.length) return null;
  return (
    <section className="notes -mx-(--pad) mt-8 border-t border-border last:border-b [[data-flush]+&]:-mt-px [section+&]:mt-0">
      <Accordion type="single" collapsible>
        <AccordionItem value="notes">
          <AccordionTrigger className="rounded-none px-(--pad) py-5 focus-visible:-outline-offset-2">
            <span className="flex flex-1 items-center gap-3 heading-20">
              {title}
              <Tag>{items.length}</Tag>
            </span>
          </AccordionTrigger>
          <AccordionContent className="px-(--pad)">
            <ul className="list-disc space-y-2 pl-5 text-sm">
              {items.map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </AccordionContent>
        </AccordionItem>
      </Accordion>
    </section>
  );
}
