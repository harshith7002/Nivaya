import { useEffect, useState } from "react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { adminStats } from "@/api.js";
import PageSkeleton from "@/components/PageSkeleton.jsx";
import AdminNav from "@/components/AdminNav.jsx";
import { Button } from "@/components/ui/button.jsx";
import { countryName } from "@/lib/countries.js";

const RANGES = [7, 30, 90];
const fmtDay = (d) =>
  new Date(`${d}T00:00:00Z`).toLocaleDateString("en-GB", { day: "numeric", month: "short", timeZone: "UTC" });

/** One metric as a column chart: a bar per UTC day, the total and the latest day in text. */
function DailyBars({ title, rows, total }) {
  const max = Math.max(1, ...rows.map((r) => r.n));
  const last = rows[rows.length - 1];
  return (
    <section className="rounded-md border-t-2 border-ink bg-surface px-4 pt-3 pb-4 shadow-record" aria-label={title}>
      <div className="flex items-baseline justify-between gap-3">
        <h2 className="label-caps text-ink">{title}</h2>
        <p className="text-sm text-ink-3">
          <span className="data text-lg font-medium text-ink">{total}</span> total ·{" "}
          <span className="data">{last?.n ?? 0}</span> today
        </p>
      </div>
      <div className="mt-3 flex h-28 items-end gap-px" role="img" aria-label={`${title}: ${total} in this period`}>
        {rows.map((r) => (
          <div
            key={r.day}
            title={`${fmtDay(r.day)}: ${r.n}`}
            className={`min-w-0 flex-1 rounded-t-[2px] ${r.n ? "bg-ink" : "bg-rule"}`}
            style={{ height: r.n ? `${Math.max(4, (r.n / max) * 100)}%` : "2px" }}
          />
        ))}
      </div>
      <div className="mt-1 flex justify-between text-xs text-ink-3">
        <span>{fmtDay(rows[0].day)}</span>
        <span>{fmtDay(last.day)}</span>
      </div>
      <details className="mt-2 text-sm">
        <summary className="cursor-pointer text-ink-3 hover:text-ink">Daily numbers</summary>
        <table className="mt-2 w-full text-left">
          <tbody>
            {[...rows].reverse().map((r) => (
              <tr key={r.day} className="border-t border-rule">
                <td className="py-1 text-ink-2">{fmtDay(r.day)}</td>
                <td className="data py-1 text-right text-ink">{r.n}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}

function TopCountries({ rows, total }) {
  const max = Math.max(1, ...rows.map((r) => r.n));
  return (
    <section className="rounded-md border-t-2 border-ink bg-surface px-4 pt-3 pb-4 shadow-record">
      <h2 className="label-caps text-ink">Top countries (searches)</h2>
      {rows.length === 0 ? (
        <p className="mt-3 text-sm text-ink-3">No searches in this period.</p>
      ) : (
        <ol className="mt-3 grid gap-2">
          {rows.map((r) => (
            <li key={r.country ?? "unknown"} className="grid grid-cols-[minmax(5.5rem,9rem)_1fr_auto] items-center gap-3 text-sm">
              <span className="truncate text-ink">{r.country ? countryName(r.country) : "Unknown"}</span>
              <span className="h-2.5 rounded-sm bg-paper-deep">
                <span className="block h-full rounded-sm bg-saffron" style={{ width: `${(r.n / max) * 100}%` }} />
              </span>
              <span className="data whitespace-nowrap text-right text-ink">
                {r.n}
                <span className="text-ink-3"> · {Math.round((r.n / Math.max(total, 1)) * 100)}%</span>
              </span>
            </li>
          ))}
        </ol>
      )}
    </section>
  );
}

export default function AdminStats() {
  const { user, profile, token, loading } = useAuth();
  const [days, setDays] = useState(30);
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    document.title = "Stats · Nivaya admin";
  }, []);
  useEffect(() => {
    if (!profile?.is_admin || !token) return undefined;
    let cancelled = false;
    setError("");
    adminStats(token, days).then(
      (d) => !cancelled && setData(d),
      (e) => !cancelled && setError(e.message)
    );
    return () => {
      cancelled = true;
    };
  }, [profile?.is_admin, token, days]);

  let body;
  if (loading || (user && !profile)) body = <PageSkeleton />;
  else if (!user) body = <p className="text-sm text-ink-2">Sign in with an admin account to see stats.</p>;
  else if (!profile?.is_admin) body = <p className="text-sm text-ink-2">This page is for Nivaya admins only.</p>;
  else if (error) body = <p role="alert" className="text-sm text-ink-2">{error}</p>;
  else if (!data) body = <p className="text-sm text-ink-2">Loading stats…</p>;
  else {
    body = (
      <div className="grid gap-5">
        <div className="grid gap-5 lg:grid-cols-3">
          <DailyBars title="Real searches" rows={data.searches} total={data.totals.searches} />
          <DailyBars title="Signups" rows={data.signups} total={data.totals.signups} />
          <DailyBars title="Reports" rows={data.reports} total={data.totals.reports} />
        </div>
        <TopCountries rows={data.countries} total={data.totals.searches} />
        <p className="text-xs text-ink-3">
          Days are UTC. Searches exclude admin accounts and bots or headless browsers; country comes from
          Cloudflare and shows as Unknown when it isn't sent. Signups exclude admins.
        </p>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-6xl px-4 py-8 sm:px-5 sm:py-12">
      <AdminNav current="stats" />
      <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
        <div>
          <h1 className="text-xl">Usage stats</h1>
          {data && (
            <p className="mt-1 text-sm text-ink-2">
              {fmtDay(data.from)} to {fmtDay(data.to)}
            </p>
          )}
        </div>
        <div role="group" aria-label="Period" className="flex gap-1">
          {RANGES.map((n) => (
            <Button key={n} size="sm" variant={days === n ? "default" : "outline"} aria-pressed={days === n} onClick={() => setDays(n)}>
              {n} days
            </Button>
          ))}
        </div>
      </div>
      {body}
    </div>
  );
}
