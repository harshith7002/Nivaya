import RiskBadge from "./RiskBadge.jsx";

const TYPE_LABEL = { conference: "Conference", journal: "Journal", proceedings_series: "Proceedings series" };

export default function VenueCard({ v, rank }) {
  return (
    <article className="rounded-xl border border-slate-200 bg-white p-4 sm:p-5">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <RiskBadge level={v.risk.level} />
        <span className="text-xs font-medium text-slate-500">
          #{rank} · {v.match_score}% match
        </span>
      </div>

      <h3 className="mt-3 font-semibold leading-snug text-slate-900">{v.name}</h3>
      <p className="mt-0.5 text-sm text-slate-500">
        {TYPE_LABEL[v.type] || v.type} · {v.publisher}
      </p>

      <div className="mt-3 flex flex-wrap gap-1.5">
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

      <details className="mt-3 rounded-lg bg-slate-50 px-3 py-2 text-sm" open={v.risk.level === "red"}>
        <summary className="cursor-pointer font-medium text-slate-700">Why this badge?</summary>
        <ul className="mt-2 list-disc space-y-1 pl-5 text-slate-600">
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

      {v.url && (
        <a
          href={v.url}
          target="_blank"
          rel="noopener noreferrer"
          className="mt-3 inline-flex items-center gap-1 text-sm font-medium text-accent-600 hover:underline"
        >
          {v.url_kind === "search" ? "See past editions" : "Official site"} ↗
        </a>
      )}
    </article>
  );
}
