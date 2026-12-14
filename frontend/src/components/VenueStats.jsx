import { BadgeCheck } from "lucide-react";
import { useCurrency } from "@/lib/currency.jsx";

/** What students who submitted here reported. Numbers only appear once there are enough reports. */
export default function VenueStats({ stats }) {
  const { money } = useCurrency();
  const inr = (n) => (n === 0 ? "Free" : money(n, "INR"));
  if (!stats) return null;
  if (!stats.enough) {
    return (
      <div className="grid gap-x-4 border-t border-rule py-2 text-sm sm:grid-cols-[9rem_1fr]">
        <p className="label-caps self-center">Students say</p>
        <p className="mt-0.5 text-ink-3 sm:mt-0">
          {stats.n === 0
            ? "No reports yet. Be the first."
            : `${stats.n} report${stats.n === 1 ? "" : "s"} so far; numbers show after ${stats.n + stats.needed}.`}
        </p>
      </div>
    );
  }
  const items = [
    stats.acceptance_rate != null && ["accepted", `${Math.round(stats.acceptance_rate * 100)}%`],
    stats.median_review_weeks != null && ["median review", `${stats.median_review_weeks} wk`],
    stats.median_fee_inr != null && ["median fee", inr(stats.median_fee_inr)],
  ].filter(Boolean);

  return (
    <div className="grid gap-x-4 border-t border-rule py-2 text-sm sm:grid-cols-[9rem_1fr]">
      <p className="label-caps pt-0.5">Students say</p>
      <div className="mt-0.5 sm:mt-0">
        <dl className="flex flex-wrap gap-x-5 gap-y-1">
          <div className="flex items-baseline gap-1.5">
            <dd className="data font-medium text-ink">{stats.n}</dd>
            <dt className="text-ink-3">reports</dt>
          </div>
          {items.map(([k, v]) => (
            <div key={k} className="flex items-baseline gap-1.5">
              <dd className="data font-medium text-ink">{v}</dd>
              <dt className="text-ink-3">{k}</dt>
            </div>
          ))}
        </dl>
        {(stats.verified > 0 || stats.top_college) && (
          <p className="mt-1 text-xs text-ink-3">
            {stats.verified > 0 && (
              <span className="mr-2 inline-flex items-center gap-1 text-accent-700">
                <BadgeCheck className="size-3.5" aria-hidden="true" />
                {stats.verified} verified author{stats.verified === 1 ? "" : "s"}
              </span>
            )}
            {stats.top_college && `${stats.top_college.count} from ${stats.top_college.name}`}
          </p>
        )}
        <p className="mt-1 text-xs text-ink-3">
          Self-reported. "Verified" means Crossref lists the student on the paper's DOI.
        </p>
      </div>
    </div>
  );
}
