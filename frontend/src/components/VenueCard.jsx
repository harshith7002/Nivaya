import { Link } from "react-router-dom";
import { Megaphone } from "lucide-react";
import RiskBadge from "./RiskBadge.jsx";
import VenueStats from "./VenueStats.jsx";
import { Button } from "@/components/ui/button.jsx";

const TYPE_LABEL = { conference: "Conference", journal: "Journal", proceedings_series: "Proceedings series" };

const SELECTIVITY_META = {
  reach: { label: "Reach", cls: "bg-amber-50 text-amber-800 border-amber-200" },
  realistic: { label: "Realistic", cls: "bg-emerald-50 text-emerald-800 border-emerald-200" },
  safe: { label: "Safe", cls: "bg-sky-50 text-sky-800 border-sky-200" },
};

function fitLabel(rank, score) {
  if (score >= 55 || (rank <= 2 && score >= 40)) {
    return { label: "Strong fit", cls: "text-emerald-700" };
  }
  if (score >= 30 || rank <= 5) {
    return { label: "Good fit", cls: "text-accent-700" };
  }
  return { label: "Possible fit", cls: "text-slate-600" };
}

// rank/match_score are absent on the venue page (no idea to match against): no fit label there.
// sample: static landing-page example, so the name isn't a link to a venue page.
export default function VenueCard({ v, rank, stats, onReport, isPage = false, sample = false, className = "" }) {
  const fit = rank != null && v.match_score != null ? fitLabel(rank, v.match_score) : null;
  const Heading = isPage ? "h1" : "h3";
  const sel = SELECTIVITY_META[v.selectivity] || SELECTIVITY_META.realistic;
  return (
    <article className={`rounded-xl border border-slate-200 bg-white p-4 sm:p-5 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-2">
        <RiskBadge level={v.risk.level} />
        {fit && (
          <span className={`text-xs font-medium ${fit.cls}`}>
            #{rank} · {fit.label}
          </span>
        )}
      </div>

      <Heading className={`mt-3 font-semibold leading-snug text-slate-900 ${isPage ? "text-xl sm:text-2xl" : ""}`}>
        {isPage || sample ? (
          v.name
        ) : (
          <Link to={`/venues/${v.id}`} className="hover:text-accent-700 hover:underline">
            {v.name}
          </Link>
        )}
      </Heading>
      <p className="mt-0.5 text-sm text-slate-500">
        {TYPE_LABEL[v.type] || v.type} · {v.publisher}
      </p>

      <div className="mt-3 flex flex-wrap gap-1.5">
        <span className={`rounded-md border px-2 py-0.5 text-xs font-medium ${sel.cls}`}>
          {sel.label}
        </span>
        {v.indexing.length ? (
          v.indexing.map((i) => (
            <span key={i} className="rounded-md bg-accent-50 px-2 py-0.5 text-xs font-medium text-accent-700">
              {i === "WoS" ? "Web of Science" : i === "IEEE" ? "IEEE Xplore" : i}
            </span>
          ))
        ) : (
          <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-600">No indexing on record</span>
        )}
      </div>

      <dl className="mt-3 grid grid-cols-[auto_1fr] gap-x-3 gap-y-1 text-sm">
        <dt className="text-slate-500">Deadline</dt>
        <dd className="text-slate-800">{v.deadline}</dd>
        <dt className="text-slate-500">Fees</dt>
        <dd className="text-slate-800">{v.fees}</dd>
        {v.matched_keywords.length > 0 && (
          <>
            <dt className="text-slate-500">Matches</dt>
            <dd className="text-slate-800">{v.matched_keywords.join(", ")}</dd>
          </>
        )}
      </dl>

      <VenueStats stats={stats} />

      <details className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm" open={v.risk.level === "red"}>
        <summary className="cursor-pointer font-medium text-slate-700">Why this badge?</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-600">
          {v.match_score != null && <li key="score">Match score: {v.match_score}%</li>}
          {v.risk.reasons.map((r) => (
            <li key={r}>{r}</li>
          ))}
          {v.fit_notes.map((n) => (
            <li key={n}>{n}</li>
          ))}
        </ul>
        {v.notes && <p className="mt-2 text-slate-600">{v.notes}</p>}
        <p className="mt-2 text-xs text-slate-500">Risk signals only. Verify on the official site.</p>
      </details>

      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-3 gap-y-2">
        {v.url && (
          <a
            href={v.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1 text-sm font-medium text-accent-600 hover:underline"
          >
            {v.url_kind === "search" ? "See past editions" : "Official site"} ↗
          </a>
        )}
        {onReport && (
          <Button variant="ghost" size="sm" onClick={() => onReport(v.id)} className="-mx-2 text-slate-600">
            <Megaphone />
            Published here? Report your result
          </Button>
        )}
      </div>
    </article>
  );
}
