import { useEffect, useRef, useState } from "react";
import { analyze } from "../api.js";
import VenueCard from "../components/VenueCard.jsx";
import OutlineView, { useCopy } from "../components/OutlineView.jsx";
import { RISK } from "../components/RiskBadge.jsx";

const FIELDS = [
  ["CS", "CSE"],
  ["IT", "IT"],
  ["ECE", "ECE"],
  ["EEE", "EEE"],
  ["Mech", "Mech"],
  ["Civil", "Civil"],
  ["Other", "Other"],
];
const BUDGETS = [
  ["free", "Free only"],
  ["5k", "Up to ₹5k"],
  ["any", "Any"],
];
const TIMELINES = [
  [1, "1 month"],
  [3, "3 months"],
  [6, "6 months"],
];
const MIN = 50;
const MAX = 1500;

function Pills({ name, options, value, onChange }) {
  return (
    <div role="radiogroup" aria-label={name} className="flex flex-wrap gap-2">
      {options.map(([val, label]) => {
        const active = value === val;
        return (
          <button
            type="button"
            role="radio"
            aria-checked={active}
            key={val}
            onClick={() => onChange(val)}
            className={`rounded-full px-3.5 py-1.5 text-sm font-medium ring-1 transition ${
              active ? "bg-accent-600 text-white ring-accent-600" : "bg-white text-slate-700 ring-slate-300 hover:bg-slate-50"
            }`}
          >
            {label}
          </button>
        );
      })}
    </div>
  );
}

function buildSummary(result) {
  const lines = [
    "📄 My paper plan (via Nivaya)",
    `Topic: ${result.domain}`,
    `Keywords: ${result.keywords.slice(0, 6).join(", ")}`,
    "",
    "Top venues:",
    ...result.venues.slice(0, 5).map((v, i) => {
      const idx = v.indexing.length ? v.indexing.join("/") : "no indexing on record";
      return `${i + 1}. ${RISK[v.risk.level].emoji} ${v.name} (${idx})`;
    }),
    "",
    "⚠️ Risk signals only, verify on each official site.",
    "Find yours: https://nivaya.xyz",
  ];
  return lines.join("\n");
}

function Loading() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 8000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="mt-10 flex flex-col items-center gap-3 text-center" role="status">
      <span className="h-8 w-8 animate-spin rounded-full border-2 border-accent-100 border-t-accent-600" />
      <p className="text-sm text-slate-600">Waking up the server / analyzing… (can take up to a minute)</p>
      {slow && (
        <p className="max-w-sm text-xs text-slate-500">
          Still working — our free server wakes from sleep on the first request.
        </p>
      )}
    </div>
  );
}

export default function Tool() {
  const [idea, setIdea] = useState("");
  const [field, setField] = useState("CS");
  const [budget, setBudget] = useState("any");
  const [timeline, setTimeline] = useState(3);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(null);
  const [realisticFirst, setRealisticFirst] = useState(true);
  const [copied, copy] = useCopy();
  const resultsRef = useRef(null);

  const len = idea.trim().length;
  const valid = len >= MIN && len <= MAX;

  async function submit(e) {
    e.preventDefault();
    if (!valid) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await analyze({ idea: idea.trim(), field, budget, timeline_months: timeline });
      setResult(data);
      setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    } catch (err) {
      const fieldMsgs = err.fields ? Object.values(err.fields).join(" ") : "";
      setError(fieldMsgs || err.message);
    } finally {
      setLoading(false);
    }
  }

  const displayedVenues = result
    ? realisticFirst
      ? [
          ...result.venues.filter((v) => v.selectivity !== "reach"),
          ...result.venues.filter((v) => v.selectivity === "reach"),
        ]
      : result.venues
    : [];
  const summary = result ? buildSummary({ ...result, venues: displayedVenues }) : "";

  return (
    <div className="mx-auto max-w-5xl px-4 py-8 sm:py-12">
      <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">Find venues for your paper</h1>
      <p className="mt-1.5 text-sm text-slate-600">
        Describe your project in a few lines, or paste your abstract.
      </p>

      <form onSubmit={submit} className="mt-6 space-y-6">
        <div>
          <label htmlFor="idea" className="text-sm font-medium text-slate-800">
            Project idea or abstract
          </label>
          <textarea
            id="idea"
            rows={6}
            maxLength={MAX}
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
            placeholder="Example: We built a low-cost IoT system using soil-moisture sensors and an ESP32 that predicts irrigation needs with a random forest model, tested on three farms near Nashik."
            className="mt-2 w-full rounded-xl border border-slate-300 p-3 text-sm leading-relaxed focus:border-accent-600 focus:outline-none focus:ring-2 focus:ring-accent-100"
          />
          <p className={`mt-1 text-right text-xs ${len > 0 && len < MIN ? "text-amber-700" : "text-slate-500"}`}>
            {len < MIN ? `${MIN - len} more characters needed` : `${len}/${MAX}`}
          </p>
        </div>

        <fieldset>
          <legend className="text-sm font-medium text-slate-800">Branch</legend>
          <div className="mt-2">
            <Pills name="Branch" options={FIELDS} value={field} onChange={setField} />
          </div>
        </fieldset>

        <div className="grid gap-6 sm:grid-cols-2">
          <fieldset>
            <legend className="text-sm font-medium text-slate-800">Publication budget</legend>
            <div className="mt-2">
              <Pills name="Budget" options={BUDGETS} value={budget} onChange={setBudget} />
            </div>
          </fieldset>
          <fieldset>
            <legend className="text-sm font-medium text-slate-800">Deadline within</legend>
            <div className="mt-2">
              <Pills name="Deadline" options={TIMELINES} value={timeline} onChange={setTimeline} />
            </div>
          </fieldset>
        </div>

        <button
          disabled={!valid || loading}
          className="w-full rounded-xl bg-accent-600 px-5 py-3 text-sm font-semibold text-white shadow-sm hover:bg-accent-700 disabled:cursor-not-allowed disabled:opacity-50 sm:w-auto"
        >
          {loading ? "Analysing…" : "Find venues"}
        </button>
      </form>

      {error && (
        <p role="alert" className="mt-6 rounded-xl border border-red-200 bg-red-50 p-4 text-sm text-red-800">
          {error}
        </p>
      )}

      {loading && <Loading />}

      {result && (
        <section ref={resultsRef} className="mt-12 scroll-mt-6">
          <div className="flex flex-wrap items-end justify-between gap-3">
            <div>
              <h2 className="text-xl font-semibold text-slate-900">Matched venues</h2>
              <p className="mt-1 text-sm text-slate-600">
                Domain: <span className="font-medium text-slate-800">{result.domain}</span>
                {result.subdomains.length > 0 && ` · ${result.subdomains.join(", ")}`}
              </p>
            </div>
            <div className="flex gap-2">
              <button
                onClick={() => copy(summary, "sum")}
                className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
              >
                {copied === "sum" ? "Copied ✓" : "Copy summary"}
              </button>
              <a
                href={`https://wa.me/?text=${encodeURIComponent(summary)}`}
                target="_blank"
                rel="noopener noreferrer"
                className="rounded-lg bg-emerald-600 px-3 py-1.5 text-sm font-medium text-white hover:bg-emerald-700"
              >
                Share on WhatsApp
              </a>
            </div>
          </div>

          <div className="mt-3 flex flex-wrap gap-1.5">
            {result.keywords.map((k) => (
              <span key={k} className="rounded-md bg-slate-100 px-2 py-0.5 text-xs text-slate-700">
                {k}
              </span>
            ))}
          </div>

          <div className="mt-4 flex flex-wrap items-center justify-between gap-3">
            <p className="rounded-lg bg-amber-50 px-3 py-2 text-xs text-amber-900">{result.disclaimer}</p>
            <label className="inline-flex cursor-pointer items-center gap-2 text-sm text-slate-700 select-none">
              <input
                type="checkbox"
                checked={realisticFirst}
                onChange={(e) => setRealisticFirst(e.target.checked)}
                className="h-4 w-4 rounded border-slate-300 text-accent-600 focus:ring-accent-500"
              />
              Show realistic options first
            </label>
          </div>

          {displayedVenues.length ? (
            <div className="mt-5 grid gap-4 md:grid-cols-2">
              {displayedVenues.map((v, i) => (
                <VenueCard key={v.id} v={v} rank={i + 1} />
              ))}
            </div>
          ) : (
            <p className="mt-5 text-sm text-slate-600">
              No venues in our list match these filters. Try a larger budget or a longer timeline.
            </p>
          )}

          <div className="mt-10">
            <OutlineView outline={result.outline} markdown={result.outline_markdown} />
          </div>
        </section>
      )}
    </div>
  );
}
