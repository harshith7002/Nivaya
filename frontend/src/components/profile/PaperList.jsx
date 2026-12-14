import { BadgeCheck, ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge.jsx";

const OUTCOME = {
  accepted: ["Accepted", "bg-ok-soft text-ok"],
  rejected: ["Rejected", "bg-bad-soft text-bad"],
  withdrawn: ["Withdrawn", "bg-paper-deep text-ink-2"],
};

export function OutcomeBadge({ outcome }) {
  const [label, cls] = OUTCOME[outcome] || [outcome, ""];
  return <Badge className={cls}>{label}</Badge>;
}

export function VerificationBadge({ verification }) {
  if (verification === "verified_author") {
    return (
      <Badge
        variant="outline"
        className="border-accent-200 bg-accent-50 text-accent-700"
        title="Crossref lists this student as an author of the DOI"
      >
        <BadgeCheck /> Verified author
      </Badge>
    );
  }
  if (verification === "doi_found") {
    return (
      <Badge variant="outline" className="text-ink-2" title="The DOI exists, but this name isn't in its author list">
        DOI found
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="text-ink-3">
      Self-reported
    </Badge>
  );
}

export function PaperItem({ paper, action }) {
  return (
    <li className="flex items-start justify-between gap-3 py-4 first:pt-0 last:pb-0">
      <div className="min-w-0">
        {paper.link ? (
          <a
            href={paper.link}
            target="_blank"
            rel="noopener noreferrer"
            className="group font-serif text-base font-semibold text-ink decoration-saffron decoration-2 underline-offset-4 hover:underline"
          >
            {paper.title}
            <ExternalLink className="ml-1 inline size-3.5 align-baseline text-ink-3" aria-hidden="true" />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        ) : (
          <p className="font-serif text-base font-semibold text-ink">{paper.title}</p>
        )}
        <p className="mt-0.5 text-sm text-ink-2">
          {[paper.venue_name, paper.year].filter(Boolean).join(" · ")}
        </p>
        <div className="mt-2 flex flex-wrap gap-1.5">
          <OutcomeBadge outcome={paper.outcome} />
          <VerificationBadge verification={paper.verification} />
        </div>
      </div>
      {action}
    </li>
  );
}

export default function PaperList({ papers, renderAction }) {
  return (
    <ul className="divide-y divide-rule">
      {papers.map((p) => (
        <PaperItem key={p.id} paper={p} action={renderAction?.(p)} />
      ))}
    </ul>
  );
}
