import { Link } from "react-router-dom";
import { ArrowUpRight, Megaphone } from "lucide-react";
import RiskBadge from "./RiskBadge.jsx";
import VenueStats from "./VenueStats.jsx";
import { Button } from "@/components/ui/button.jsx";
import { useCurrency } from "@/lib/currency.jsx";

const TYPE_LABEL = { conference: "Conference", journal: "Journal", proceedings_series: "Proceedings series" };

const SELECTIVITY = {
  reach: "Reach: selective, worth a try with strong results",
  realistic: "Realistic for a solid student project",
  safe: "Safe: accepts most sound student papers",
};

const INDEX_NAME = { WoS: "Web of Science", IEEE: "IEEE Xplore" };

// "2026-10" -> "Oct 2026"; "2026-10-05" -> "5 Oct 2026".
function feeDate(s) {
  const [y, m, d] = s.split("-").map(Number);
  const month = new Date(Date.UTC(y, (m || 1) - 1, 1)).toLocaleString("en-GB", { month: "short", timeZone: "UTC" });
  return d ? `${d} ${month} ${y}` : `${month} ${y}`;
}

/** Fee line in the reader's currency when we have an amount; otherwise the server's wording. */
function feeText(v, money) {
  const f = v.fee;
  if (!f) return v.fees;
  if (f.model === "free" || f.apc_usd === 0 || f.apc_inr === 0) return v.fees;
  if (typeof f.apc_usd === "number") {
    return f.up_to
      ? `Up to ${money(f.apc_usd, "USD")} APC (check site)`
      : `~${money(f.apc_usd, "USD")} APC (approx., check site)`;
  }
  if (typeof f.apc_inr === "number") return `~${money(f.apc_inr, "INR")} APC (approx., check site)`;
  return v.fees;
}

// One record in the catalogue: venue facts in a ruled list, data in mono, and the reasons always open,
// as numbered notes. rank/match_score are absent on the venue page; sample is the static landing example.
export default function VenueCard({ v, rank, stats, onReport, isPage = false, sample = false, level, className = "" }) {
  // Heading level follows the page outline: h1 on the venue page, h2 on the landing page, h3 in results.
  const lvl = level ?? (isPage ? 1 : 3);
  const Heading = `h${lvl}`;
  const SubHeading = `h${Math.min(lvl + 1, 6)}`;
  const { money } = useCurrency();
  const notes = [...v.risk.reasons, ...v.fit_notes];
  const rows = [
    [
      "Indexed in",
      v.indexing.length ? (
        <span className="data">{v.indexing.map((i) => INDEX_NAME[i] || i).join(" · ")}</span>
      ) : (
        "No indexing on record"
      ),
    ],
    [
      "Fees",
      <>
        <span className="data">{feeText(v, money)}</span>
        {v.fee?.source && (
          <span className="block text-xs text-ink-3">
            Source: {v.fee.source}
            {v.fee.checked ? `, checked ${feeDate(v.fee.checked)}` : ""}
          </span>
        )}
      </>,
    ],
    ["Deadline", v.deadline],
    ["Selectivity", SELECTIVITY[v.selectivity] || SELECTIVITY.realistic],
  ];

  return (
    <article className={`rounded-md border-t-2 border-ink bg-surface px-4 pt-3 pb-4 shadow-record sm:px-6 sm:pb-5 ${className}`}>
      <div className="flex flex-wrap items-center justify-between gap-x-3 gap-y-1 border-b border-rule pb-1 sm:pb-2.5">
        <p className="label-caps">
          {rank != null && <span className="data mr-2 text-ink">#{String(rank).padStart(2, "0")}</span>}
          {TYPE_LABEL[v.type] || v.type} · {v.publisher}
        </p>
        <RiskBadge level={v.risk.level} />
      </div>

      <Heading className={`mt-3 ${isPage ? "text-xl" : "text-lg"}`}>
        {isPage || sample ? (
          v.name
        ) : (
          <Link to={`/venues/${v.id}`} className="decoration-saffron decoration-2 underline-offset-4 hover:underline">
            {v.name}
          </Link>
        )}
      </Heading>

      {(v.match_score != null || v.matched_keywords.length > 0) && (
        <p className="mt-1.5 text-sm text-ink-3">
          {v.match_score != null && (
            <>
              Fit <span className="data font-medium text-ink">{v.match_score}/100</span>
            </>
          )}
          {v.match_score != null && v.matched_keywords.length > 0 && " · "}
          {v.matched_keywords.length > 0 && (
            <>
              matches your abstract on <em className="font-serif text-ink-2">{v.matched_keywords.join(", ")}</em>
            </>
          )}
        </p>
      )}

      <dl className="mt-3 text-sm">
        {rows.map(([k, val]) => (
          <div key={k} className="grid gap-x-4 border-t border-rule py-2 sm:grid-cols-[9rem_1fr]">
            <dt className="label-caps self-center">{k}</dt>
            <dd className="mt-0.5 text-ink sm:mt-0">{val}</dd>
          </div>
        ))}
      </dl>

      <VenueStats stats={stats} />

      {notes.length > 0 && (
        <section className="mt-3 border-t border-rule pt-3" aria-label="Why we gave this rating">
          <SubHeading className="label-caps font-sans tracking-[0.1em]">Why we say {(v.risk.level === "red" ? "predatory signals" : v.risk.level === "green" ? "low risk" : "check first")}</SubHeading>
          <ol className="mt-2 space-y-1.5 text-sm text-ink-2">
            {notes.map((n, i) => (
              <li key={n} className="grid grid-cols-[1.1rem_1fr]">
                <span className="data text-xs leading-6 text-saffron-ink" aria-hidden="true">
                  {i + 1}
                </span>
                <span>{n}</span>
              </li>
            ))}
          </ol>
          {v.notes && <p className="mt-2 text-sm text-ink-2">{v.notes}</p>}
        </section>
      )}

      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-3 border-t border-rule pt-2">
        {v.url && (
          <a
            href={v.url}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex min-h-11 items-center gap-1 text-sm font-medium text-accent-600 hover:underline sm:min-h-9"
          >
            {v.url_kind === "search" ? "See past editions" : "Official site"}
            <ArrowUpRight className="size-4" aria-hidden="true" />
            <span className="sr-only">(opens in a new tab)</span>
          </a>
        )}
        {onReport && (
          <Button variant="ghost" size="sm" onClick={() => onReport(v.id)} className="-mx-2 text-ink-2">
            <Megaphone aria-hidden="true" />
            Published here? Add your result
          </Button>
        )}
      </div>
      <p className="mt-1 font-serif text-xs italic text-ink-3">
        Risk signals, not a verdict. Confirm indexing and fees on the official site before paying.
      </p>
    </article>
  );
}
