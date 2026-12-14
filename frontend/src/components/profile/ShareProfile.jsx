import { useState } from "react";
import { Check, Copy, Share2 } from "lucide-react";
import { Button } from "@/components/ui/button.jsx";
import { LinkedInIcon } from "./BrandIcons.jsx";

export default function ShareProfile({ username, name }) {
  const [copied, setCopied] = useState(false);
  const url = `${window.location.origin}/u/${username}`;
  const text = `${name || username}'s publications on Nivaya`;
  const canNativeShare = typeof navigator !== "undefined" && !!navigator.share;

  async function copy() {
    try {
      await navigator.clipboard.writeText(url);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      window.prompt("Copy this link:", url);
    }
  }

  return (
    <div className="flex flex-wrap gap-2">
      <Button asChild size="lg" className="bg-linkedin text-white hover:bg-linkedin-deep">
        <a
          href={`https://www.linkedin.com/sharing/share-offsite/?url=${encodeURIComponent(url)}`}
          target="_blank"
          rel="noopener noreferrer"
        >
          <LinkedInIcon className="size-4" />
          Share on LinkedIn
        </a>
      </Button>
      <Button variant="outline" size="lg" onClick={copy} aria-live="polite">
        {copied ? <Check /> : <Copy />}
        {copied ? "Copied" : "Copy link"}
      </Button>
      {canNativeShare && (
        <Button
          variant="outline"
          size="lg"
          onClick={() => navigator.share({ title: text, url }).catch(() => {})}
          aria-label="More sharing options"
        >
          <Share2 />
          <span className="sm:hidden">Share</span>
          <span className="hidden sm:inline">More</span>
        </Button>
      )}
    </div>
  );
}
