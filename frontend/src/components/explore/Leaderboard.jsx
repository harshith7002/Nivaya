import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Trophy } from "lucide-react";
import { getLeaderboard } from "@/api.js";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card.jsx";
import { Skeleton } from "@/components/ui/skeleton.jsx";

const MEDAL = ["bg-amber-100 text-amber-800", "bg-slate-200 text-slate-700", "bg-orange-100 text-orange-800"];

export default function Leaderboard({ onPickCollege, activeCollege }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getLeaderboard().then(setData, (e) => setError(e.message));
  }, []);

  return (
    <Card id="leaderboard" className="scroll-mt-4">
      <CardHeader>
        <CardTitle className="flex items-center gap-2">
          <Trophy className="size-4 text-amber-600" aria-hidden="true" />
          Top colleges {data ? data.year : ""}
        </CardTitle>
        <CardDescription>Verified-author publications this year. A co-authored paper counts once per college.</CardDescription>
      </CardHeader>
      <CardContent>
        {error ? (
          <p className="text-sm text-destructive">{error}</p>
        ) : !data ? (
          <div className="grid gap-2" aria-busy="true">
            {[0, 1, 2].map((i) => (
              <Skeleton key={i} className="h-9 w-full" />
            ))}
          </div>
        ) : data.colleges.length === 0 ? (
          <p className="text-sm text-slate-600">
            No verified publications yet this year.{" "}
            <Link to="/settings#papers" className="font-medium text-accent-600 underline">
              Add yours with a DOI
            </Link>{" "}
            to put your college on the board.
          </p>
        ) : (
          <ol className="grid grid-cols-1 gap-1">
            {data.colleges.map((c) => (
              <li key={c.college} className="min-w-0">
                <button
                  type="button"
                  onClick={() => onPickCollege?.(c.college)}
                  aria-pressed={activeCollege === c.college}
                  className={`flex w-full items-center gap-3 rounded-lg px-2 py-1.5 text-left hover:bg-slate-50 ${
                    activeCollege === c.college ? "bg-accent-50" : ""
                  }`}
                  title={`Show papers from ${c.college}`}
                >
                  <span
                    className={`grid size-7 shrink-0 place-items-center rounded-full text-xs font-semibold ${
                      MEDAL[c.rank - 1] || "bg-slate-100 text-slate-600"
                    }`}
                  >
                    {c.rank}
                  </span>
                  <span className="min-w-0 flex-1">
                    <span className="line-clamp-2 text-sm font-medium leading-snug text-slate-900">{c.college}</span>
                    <span className="block text-xs text-slate-500">
                      {c.students} student{c.students === 1 ? "" : "s"}
                    </span>
                  </span>
                  <span className="text-right">
                    <span className="block text-sm font-semibold text-slate-900">{c.papers}</span>
                    <span className="block text-[11px] text-slate-500">paper{c.papers === 1 ? "" : "s"}</span>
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
