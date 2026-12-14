import { lazy, Suspense, useCallback, useEffect, useRef, useState } from "react";
import { Check, Copy, Megaphone, Send } from "lucide-react";
import { analyze, getVenueStats } from "../api.js";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { Button } from "@/components/ui/button.jsx";
import { Switch } from "@/components/ui/switch.jsx";
import { CurrencySelect, LOW_BUDGET, formatMoney, useCurrency } from "@/lib/currency.jsx";
import { PENDING_REPORT_KEY } from "@/components/reportKeys.js";

// The report form (and its pickers) loads the first time someone opens it.
const ReportDialog = lazy(() => import("@/components/ReportDialog.jsx"));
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
// "low" is a ceiling in the reader's currency (LOW_BUDGET), sent as {max, currency}.
const budgetOptions = (currency) => [
  ["free", "Free only"],
  ["low", `Up to ${formatMoney(LOW_BUDGET[currency], currency, true)}`],
  ["any", "Any"],
];
const TIMELINES = [
  [1, "1 month"],
  [3, "3 months"],
  [6, "6 months"],
];
const MIN = 50;
const MAX = 1500;
// Keeps the last result across the Google sign-in redirect (same tab only).
const LAST_RESULT_KEY = "nivaya:lastResult";

function readSession(key) {
  try {
    return JSON.parse(sessionStorage.getItem(key) || "null");
  } catch {
    return null;
  }
}
function writeSession(key, value) {
  try {
    if (value == null) sessionStorage.removeItem(key);
    else sessionStorage.setItem(key, JSON.stringify(value));
  } catch {
    /* storage full or blocked: not critical */
  }
}

function Pills({ name, options, value, onChange }) {
  // Real radio inputs: arrow keys move between options, and screen readers announce the group.
  return (
    <div role="radiogroup" aria-label={name} className="flex flex-wrap gap-2">
      {options.map(([val, label]) => (
        <label key={val} className="cursor-pointer">
          <input
            type="radio"
            name={name}
            value={val}
            checked={value === val}
            onChange={() => onChange(val)}
            className="peer sr-only"
          />
          <span className="flex min-h-11 items-center rounded-md border border-rule-strong bg-surface px-3.5 text-sm font-medium text-ink-2 transition-colors peer-checked:border-ink peer-checked:bg-ink peer-checked:text-paper peer-focus-visible:outline-2 peer-focus-visible:outline-offset-2 peer-focus-visible:outline-accent-500 hover:border-ink sm:min-h-9">
            {label}
          </span>
        </label>
      ))}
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

function SkeletonRecord() {
  return (
    <div className="rounded-md border-t-2 border-rule-strong bg-surface px-4 pt-3 pb-5 shadow-record sm:px-6" aria-hidden="true">
      <div className="flex justify-between border-b border-rule pb-3">
        <div className="h-3 w-40 animate-pulse rounded-sm bg-paper-deep" />
        <div className="h-3 w-20 animate-pulse rounded-sm bg-paper-deep" />
      </div>
      <div className="mt-4 h-5 w-3/4 animate-pulse rounded-sm bg-paper-deep" />
      <div className="mt-2 h-3 w-1/2 animate-pulse rounded-sm bg-paper-deep" />
      {[0, 1, 2].map((i) => (
        <div key={i} className="mt-4 h-3 w-full animate-pulse rounded-sm bg-paper-deep" />
      ))}
    </div>
  );
}

function Loading() {
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 8000);
    return () => clearTimeout(t);
  }, []);
  return (
    <section className="mt-12" aria-busy="true">
      <p role="status" className="text-sm text-ink-2">
        Reading your abstract and checking it against 118 venues…
        {slow && (
          <span className="mt-1 block text-ink-3">
            Still going. Our free server sleeps when nobody's using it, so the first search can take up to a minute.
          </span>
        )}
      </p>
      <div className="mt-5 grid gap-5">
        <SkeletonRecord />
        <SkeletonRecord />
      </div>
    </section>
  );
}

export default function Tool() {
  const [saved] = useState(() => readSession(LAST_RESULT_KEY));
  const [idea, setIdea] = useState(saved?.idea ?? "");
  const [field, setField] = useState(saved?.field ?? "CS");
  const [budget, setBudget] = useState(saved?.budget === "5k" ? "low" : saved?.budget ?? "any");
  const [popularIndia, setPopularIndia] = useState(saved?.popularIndia ?? false);
  const { currency } = useCurrency();
  const [timeline, setTimeline] = useState(saved?.timeline ?? 3);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [result, setResult] = useState(saved?.result ?? null);
  const [stats, setStats] = useState({});
  const [report, setReport] = useState({ open: false, venueId: null });
  const { user, token } = useAuth();
  const [realisticFirst, setRealisticFirst] = useState(true);
  const [copied, copy] = useCopy();
  const resultsRef = useRef(null);

  const len = idea.trim().length;
  const valid = len >= MIN && len <= MAX;

  async function submit(e) {
    e?.preventDefault();
    if (!valid) return;
    setLoading(true);
    setError(null);
    setResult(null);
    try {
      const data = await analyze({
        idea: idea.trim(),
        field,
        budget: budget === "low" ? { max: LOW_BUDGET[currency], currency } : budget,
        timeline_months: timeline,
        ...(popularIndia ? { popular_in: "IN" } : {}),
      }, token);
      setResult(data);
      writeSession(LAST_RESULT_KEY, { result: data, idea, field, budget, timeline, popularIndia });
      setTimeout(() => resultsRef.current?.scrollIntoView({ behavior: "smooth", block: "start" }), 50);
    } catch (err) {
      const fieldMsgs = err.fields ? Object.values(err.fields).join(" ") : "";
      setError(fieldMsgs || err.message);
    } finally {
      setLoading(false);
    }
  }

  const venueIds = result ? result.venues.map((v) => v.id).join(",") : "";
  const loadStats = useCallback(() => {
    if (!venueIds) return;
    getVenueStats(venueIds.split(","))
      .then((d) => setStats(d.stats || {}))
      .catch(() => setStats({})); // stats are a bonus; never block results
  }, [venueIds]);
  useEffect(loadStats, [loadStats]);

  // Back from Google sign-in with a report in progress: reopen the form.
  useEffect(() => {
    const pending = user && readSession(PENDING_REPORT_KEY);
    if (pending) {
      writeSession(PENDING_REPORT_KEY, null);
      setReport({ open: true, used: true, venueId: pending === "other" ? null : pending });
    }
  }, [user]);

  const openReport = (venueId = null) => setReport({ open: true, used: true, venueId });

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
    <div className="mx-auto max-w-3xl px-4 py-10 sm:py-14">
      <p className="label-caps">Find a venue</p>
      <h1 className="mt-3 text-xl">Where should this project be published?</h1>
      <p className="mt-3 text-base text-ink-2">
        Paste your abstract or describe the project in a few lines: what you built, how, and what you found. We'll
        match it to conferences and journals we've checked, and tell you which ones to avoid.
      </p>

      <form onSubmit={submit} className="mt-8 space-y-7">
        <div>
          <div className="flex items-baseline justify-between gap-3">
            <label htmlFor="idea" className="label-caps text-ink">
              Your abstract or project idea
            </label>
            <span
              className={`data shrink-0 whitespace-nowrap text-xs ${len > 0 && len < MIN ? "text-warn" : "text-ink-3"}`}
              aria-live="polite"
            >
              {len > 0 && len < MIN ? `${MIN - len} more chars` : `${len} / ${MAX}`}
            </span>
          </div>
          <textarea
            id="idea"
            rows={7}
            maxLength={MAX}
            value={idea}
            onChange={(e) => setIdea(e.target.value)}
            placeholder="Example: A low-cost soil-moisture network on ESP32 boards that predicts irrigation needs with a random forest, tested on three farms near Nashik. It cut water use by about 18%."
            className="mt-2 w-full rounded-md border border-rule-strong bg-surface p-3.5 text-base leading-relaxed placeholder:text-ink-3 focus:border-accent-500 focus:outline-2 focus:outline-offset-0 focus:outline-accent-500/30"
          />
        </div>

        <fieldset>
          <legend className="label-caps text-ink">Branch</legend>
          <div className="mt-2">
            <Pills name="Branch" options={FIELDS} value={field} onChange={setField} />
          </div>
        </fieldset>

        <div className="grid gap-7 sm:grid-cols-2">
          <fieldset>
            <legend className="label-caps text-ink">Budget for fees</legend>
            <div className="mt-2">
              <Pills name="Budget" options={budgetOptions(currency)} value={budget} onChange={setBudget} />
            </div>
            <CurrencySelect id="tool-currency" className="mt-3" label="Show fees in" />
          </fieldset>
          <fieldset>
            <legend className="label-caps text-ink">Need a deadline within</legend>
            <div className="mt-2">
              <Pills name="Deadline" options={TIMELINES} value={timeline} onChange={setTimeline} />
            </div>
          </fieldset>
        </div>

        <div className="flex items-start gap-3">
          <Switch id="popular-india" checked={popularIndia} onCheckedChange={setPopularIndia} className="mt-0.5" />
          <label htmlFor="popular-india" className="cursor-pointer text-sm">
            <span className="font-medium text-ink">Popular in India</span>
            <span className="block text-ink-3">
              Only venues that Indian students commonly publish in. Leave off to include international venues too.
            </span>
          </label>
        </div>

        <div className="flex flex-col gap-3 border-t border-rule pt-5 sm:flex-row sm:items-center">
          <Button type="submit" size="lg" disabled={!valid || loading} className="w-full sm:w-auto sm:px-6">
            {loading ? "Checking…" : "Check my abstract"}
          </Button>
          <p className="text-sm text-ink-3">Free, no sign-in needed. We don't store your abstract.</p>
        </div>
      </form>

      {error && (
        <div role="alert" className="mt-8 border-l-2 border-bad bg-bad-soft px-4 py-3">
          <p className="font-semibold text-ink">We couldn't check your abstract.</p>
          <p className="mt-1 text-sm text-ink-2">{error}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={submit} disabled={!valid}>
            Try again
          </Button>
        </div>
      )}

      {loading && <Loading />}

      {!result && !loading && !error && (
        <aside className="mt-12 border-t border-rule pt-6 text-sm text-ink-2">
          <p className="label-caps">What you'll get</p>
          <ul className="mt-3 grid gap-2 sm:grid-cols-3 sm:gap-6">
            <li>
              <span className="data text-ink">Up to 8</span> venues that fit your topic, budget and deadline.
            </li>
            <li>A risk rating for each, with the reasons written out, not hidden.</li>
            <li>A section-by-section outline you can start writing from.</li>
          </ul>
        </aside>
      )}

      {result && (
        <section ref={resultsRef} className="mt-14 scroll-mt-6" aria-labelledby="results-heading">
          <div className="border-t-2 border-ink pt-4">
            <p className="label-caps">
              <span className="data">{displayedVenues.length}</span> matches · {result.domain}
              {result.subdomains.length > 0 && ` · ${result.subdomains.join(", ")}`}
            </p>
            <h2 id="results-heading" className="mt-2 text-xl">
              Venues for your project
            </h2>
            <p className="mt-2 text-sm text-ink-3">
              Keywords we picked up: <span className="text-ink-2">{result.keywords.join(", ")}</span>
            </p>
          </div>

          <div className="mt-5 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
            <label className="inline-flex min-h-11 cursor-pointer items-center gap-2.5 text-sm text-ink-2 select-none sm:min-h-9">
              <input
                type="checkbox"
                checked={realisticFirst}
                onChange={(e) => setRealisticFirst(e.target.checked)}
                className="size-4 accent-ink"
              />
              Realistic options first
            </label>
            <div className="flex gap-2">
              <Button variant="outline" size="sm" onClick={() => copy(summary, "sum")}>
                {copied === "sum" ? <Check className="text-ok" aria-hidden="true" /> : <Copy aria-hidden="true" />}
                <span aria-live="polite">{copied === "sum" ? "Copied" : "Copy summary"}</span>
              </Button>
              <Button variant="outline" size="sm" asChild>
                <a href={`https://wa.me/?text=${encodeURIComponent(summary)}`} target="_blank" rel="noopener noreferrer">
                  <Send aria-hidden="true" />
                  Send on WhatsApp
                </a>
              </Button>
            </div>
          </div>

          {displayedVenues.length ? (
            <ol className="mt-6 grid gap-6">
              {displayedVenues.map((v, i) => (
                <li key={v.id}>
                  <VenueCard v={v} rank={i + 1} stats={stats[v.id]} onReport={openReport} />
                </li>
              ))}
            </ol>
          ) : (
            <div className="mt-6 border-l-2 border-saffron bg-surface px-4 py-4">
              <p className="font-semibold text-ink">Nothing in our list fits these filters.</p>
              <p className="mt-1 text-sm text-ink-2">
                Most indexed venues charge a registration fee and run on a 3–6 month cycle. Try "Any" budget or a
                longer deadline.
              </p>
            </div>
          )}

          <p className="mt-6 font-serif text-sm italic text-ink-3">{result.disclaimer}</p>

          <div className="mt-8 flex flex-col items-start gap-3 border-y border-rule py-5 sm:flex-row sm:items-center sm:justify-between">
            <div>
              <p className="font-serif text-lg font-semibold text-ink">Already published, or rejected?</p>
              <p className="mt-1 text-sm text-ink-2">
                Tell us how it went. Your seniors' numbers are how the next batch avoids a bad venue.
              </p>
            </div>
            <Button variant="outline" onClick={() => openReport(null)} className="shrink-0">
              <Megaphone aria-hidden="true" />
              Add your result
            </Button>
          </div>

          <div className="mt-12">
            <OutlineView outline={result.outline} markdown={result.outline_markdown} />
          </div>
        </section>
      )}

      {report.used && (
        <Suspense fallback={null}>
          <ReportDialog
            open={report.open}
            venueId={report.venueId}
            onOpenChange={(open) => setReport((r) => ({ ...r, open }))}
            onReported={loadStats}
          />
        </Suspense>
      )}
    </div>
  );
}
