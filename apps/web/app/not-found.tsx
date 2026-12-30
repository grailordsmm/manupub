import { Site } from "@/components/site";
import { Button } from "@/components/ui/button";

export const metadata = {
  title: "Page Not Found | BookHiiv",
  description: "This page doesn’t exist or has moved.",
};

/* The export writes this to 404.html, which the server returns for an unknown
   address. */
export default function NotFound() {
  return (
    <Site>
      <header className="px-4 py-8 sm:px-8 sm:py-10 lg:py-14">
        <h1 tabIndex={-1} className="type-display">
          Page Not Found
        </h1>
        <p className="mt-4 max-w-[34rem] type-lead text-muted-foreground lg:mt-5">
          This page doesn’t exist or has moved. Check the address, or start
          again from the homepage.
        </p>
        <div className="mt-7 flex flex-wrap gap-3">
          <Button asChild size="lg" variant="outline">
            <a href="/">Go to Homepage</a>
          </Button>
          <Button asChild size="lg" variant="outline">
            <a href="/formatting-guidelines/">Formatting Guidelines</a>
          </Button>
        </div>
      </header>
    </Site>
  );
}
