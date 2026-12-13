import { BadgeCheck, ExternalLink } from "lucide-react";
import { Badge } from "@/components/ui/badge.jsx";

const OUTCOME = {
  accepted: ["Accepted", "bg-emerald-50 text-emerald-800"],
  rejected: ["Rejected", "bg-red-50 text-red-800"],
  withdrawn: ["Withdrawn", "bg-slate-100 text-slate-700"],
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
        className="border-emerald-200 text-emerald-700"
        title="Crossref lists this student as an author of the DOI"
      >
        <BadgeCheck /> Verified author
      </Badge>
    );
  }
  if (verification === "doi_found") {
    return (
      <Badge variant="outline" className="text-amber-700" title="The DOI exists, but this name isn't in its author list">
        DOI found
      </Badge>
    );
  }
  return (
    <Badge variant="outline" className="text-slate-500">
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
            className="group font-medium text-slate-900 hover:text-accent-600"
          >
            {paper.title}
            <ExternalLink className="ml-1 inline size-3.5 align-baseline text-slate-400 group-hover:text-accent-600" aria-hidden="true" />
            <span className="sr-only"> (opens in a new tab)</span>
          </a>
        ) : (
          <p className="font-medium text-slate-900">{paper.title}</p>
        )}
        <p className="mt-0.5 text-sm text-slate-600">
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
    <ul className="divide-y divide-slate-100">
      {papers.map((p) => (
        <PaperItem key={p.id} paper={p} action={renderAction?.(p)} />
      ))}
    </ul>
  );
}
