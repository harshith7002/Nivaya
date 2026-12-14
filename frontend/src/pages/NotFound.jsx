import { useEffect } from "react";
import { Link } from "react-router-dom";
import { Button } from "@/components/ui/button.jsx";

export default function NotFound() {
  useEffect(() => {
    document.title = "Page not found · Nivaya";
  }, []);
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 sm:py-24">
      <p className="label-caps">Error 404</p>
      <h1 className="mt-3 text-xl sm:text-2xl">This page isn't in our catalogue.</h1>
      <p className="mt-4 text-base text-ink-2">
        The link may be old, or the address may have a typo. If someone shared a profile with you, it may have been
        made private.
      </p>
      <div className="mt-8 flex flex-col gap-3 sm:flex-row">
        <Button asChild>
          <Link to="/app">Find a venue for your paper</Link>
        </Button>
        <Button asChild variant="outline">
          <Link to="/explore">Browse student papers</Link>
        </Button>
      </div>
    </div>
  );
}
