import { BadgeCheck, Users } from "lucide-react";

const inr = (n) => (n === 0 ? "Free" : `₹${n.toLocaleString("en-IN")}`);

/** Aggregated student outcome reports for one venue. Only shown once there are enough reports. */
export default function VenueStats({ stats }) {
  if (!stats) return null;
  if (!stats.enough) {
    return (
      <p className="mt-3 text-xs text-slate-500">
        {stats.n === 0
          ? "No student reports yet."
          : `${stats.n} student report${stats.n === 1 ? "" : "s"} so far. Stats show after ${stats.n + stats.needed}.`}
      </p>
    );
  }
  const items = [
    stats.acceptance_rate != null && ["Acceptance", `${Math.round(stats.acceptance_rate * 100)}%`],
    stats.median_review_weeks != null && ["Median review", `${stats.median_review_weeks} wk`],
    stats.median_fee_inr != null && ["Median fee", inr(stats.median_fee_inr)],
  ].filter(Boolean);

  return (
    <div className="mt-3 rounded-lg border border-slate-200 px-3 py-2.5">
      <p className="flex items-center gap-1.5 text-xs font-medium text-slate-700">
        <Users className="size-3.5" aria-hidden="true" />
        From {stats.n} student reports
        {stats.verified > 0 && (
          <span className="ml-1 inline-flex items-center gap-0.5 font-normal text-emerald-700">
            <BadgeCheck className="size-3.5" aria-hidden="true" />
            {stats.verified} verified author{stats.verified === 1 ? "" : "s"}
          </span>
        )}
      </p>
      {items.length > 0 && (
        <dl className="mt-2 grid grid-cols-3 gap-2">
          {items.map(([k, v]) => (
            <div key={k}>
              <dt className="text-[11px] text-slate-500">{k}</dt>
              <dd className="text-sm font-semibold text-slate-900">{v}</dd>
            </div>
          ))}
        </dl>
      )}
      {stats.top_college && (
        <p className="mt-2 text-xs text-slate-600">
          {stats.top_college.count} students from {stats.top_college.name} published here
        </p>
      )}
      <p className="mt-1.5 text-[11px] text-slate-500">Self-reported by students. Verified author means Crossref lists the student on the DOI.</p>
    </div>
  );
}
