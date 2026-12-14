import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trophy } from "lucide-react";
import { getLeaderboard } from "@/api.js";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card.jsx";
import { Skeleton } from "@/components/ui/skeleton.jsx";
import { countryName } from "@/lib/countries.js";

const MEDAL = ["bg-saffron text-ink", "bg-paper-deep text-ink", "bg-saffron-soft text-saffron-ink"];

const keyOf = (c) => c.ror_id || c.college;

/** country: optional ISO code; the board then ranks only institutions in that country. */
export default function Leaderboard({ onPickCollege, activeCollege, country = "" }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    setData(null);
    setError("");
    getLeaderboard(undefined, country).then(
      (d) => !cancelled && setData(d),
      (e) => !cancelled && setError(e.message)
    );
    return () => {
      cancelled = true;
    };
  }, [country]);

  return (
    <Card id="leaderboard" className="scroll-mt-4">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="size-4 text-saffron-ink" aria-hidden="true" />
          Top institutions {data ? <span className="data text-base font-normal text-ink-3">{data.year}</span> : ""}
        </CardTitle>
        <CardDescription>
          Verified-author publications this year{country ? ` in ${countryName(country)}` : ""}. A co-authored paper
          counts once per institution.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {error ? (
          <p role="alert" className="text-sm text-ink-2">
            The leaderboard didn't load. <span className="text-ink-3">{error}</span>
          </p>
        ) : !data ? (
          <div className="grid gap-2" aria-busy="true">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-9 w-full" />
            ))}
          </div>
        ) : data.colleges.length === 0 ? (
          <p className="text-sm text-ink-2">
            No verified publications yet this year{country ? ` in ${countryName(country)}` : ""}.{" "}
            <Link to="/settings#papers" className="font-medium text-accent-600 underline">
              Add yours with a DOI
            </Link>{" "}
            to put your institution on the board.
          </p>
        ) : (
          <ol className="grid grid-cols-1 gap-1">
            {data.colleges.map((c) => (
              <li key={keyOf(c)} className="min-w-0">
                <button
                  type="button"
                  onClick={() => onPickCollege?.(c)}
                  aria-pressed={activeCollege === keyOf(c)}
                  className={`flex min-h-12 w-full items-center gap-3 rounded-md px-2 py-1.5 text-left hover:bg-paper-deep ${
                    activeCollege === keyOf(c) ? "bg-paper-deep ring-1 ring-ink" : ""
                  }`}
                  title={`Show papers from ${c.college}`}
                >
                  <span
                    className={`data grid size-7 shrink-0 place-items-center rounded-sm text-xs font-medium ${
                      MEDAL[c.rank - 1] || "bg-paper-deep text-ink-2"
                    }`}
                  >
                    {c.rank}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 text-sm font-medium leading-snug text-ink">{c.college}</span>
                    <span className="block text-xs text-ink-3">
                      {c.students} student{c.students === 1 ? "" : "s"}
                      {!country && c.country ? ` · ${countryName(c.country)}` : ""}
                    </span>
                  </span>
                  <span className="text-right">
                    <span className="data block text-sm font-medium text-ink">{c.papers}</span>
                    <span className="block text-xs text-ink-3">paper{c.papers === 1 ? "" : "s"}</span>
                  </span>
                </button>
              </li>
            ))}
          </ol>
        )}
      </CardContent>
    </Card>
  );
}
