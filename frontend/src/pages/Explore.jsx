import { useEffect, useMemo, useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { ChevronLeft, ChevronRight, Search, X } from "lucide-react";
import { getExplore, getReportOptions } from "@/api.js";
import { Button } from "@/components/ui/button.jsx";
import { InputGroup, InputGroupAddon, InputGroupInput } from "@/components/ui/input-group.jsx";
import { Card, CardContent } from "@/components/ui/card.jsx";
import { Skeleton } from "@/components/ui/skeleton.jsx";
import Combobox from "@/components/Combobox.jsx";
import FeedItem from "@/components/explore/FeedItem.jsx";
import InstitutionPicker from "@/components/InstitutionPicker.jsx";
import { COUNTRY_OPTIONS } from "@/lib/countries.js";
import Leaderboard from "@/components/explore/Leaderboard.jsx";

// Sent to the API. "cname" (the chosen institution's display name) only labels the picker.
const FILTERS = ["q", "college", "country", "branch", "venue", "year"];
const isRorId = (v) => /^0[a-z0-9]{6}[0-9]{2}$/.test(v || "");

function FeedSkeleton() {
  // After a few seconds, explain the wait: the free server may be waking up (requests retry meanwhile).
  const [slow, setSlow] = useState(false);
  useEffect(() => {
    const t = setTimeout(() => setSlow(true), 6000);
    return () => clearTimeout(t);
  }, []);
  return (
    <div className="grid gap-5" aria-busy="true" aria-label="Loading papers">
      {slow && (
        <p role="status" className="text-sm text-ink-3">
          Still loading. Our free server sleeps when nobody's using it, so the first visit can take up to a minute.
        </p>
      )}
      {[0, 1, 2, 3].map((i) => (
        <div key={i} className="grid gap-2">
          <Skeleton className="h-5 w-4/5" />
          <Skeleton className="h-4 w-1/3" />
          <Skeleton className="h-5 w-1/2" />
        </div>
      ))}
    </div>
  );
}

export default function Explore() {
  const [params, setParams] = useSearchParams();
  const filters = Object.fromEntries(FILTERS.map((k) => [k, params.get(k) || ""]));
  const page = Math.max(1, Number(params.get("page")) || 1);
  const [opts, setOpts] = useState(null);
  const [q, setQ] = useState(filters.q);
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [retry, setRetry] = useState(0);

  useEffect(() => {
    document.title = "Explore student publications · Nivaya";
    getReportOptions().then(setOpts, () => setOpts({ venues: [], colleges: [], branches: [] }));
  }, []);

  // Push filter changes into the URL (shareable), always back to page 1.
  function setFilters(changes) {
    const next = new URLSearchParams(params);
    for (const [key, value] of Object.entries(changes)) {
      if (value) next.set(key, value);
      else next.delete(key);
    }
    next.delete("page");
    setParams(next);
  }
  const setFilter = (key, value) => setFilters({ [key]: value });
  const pickInstitution = (v) => setFilters({ college: v ? v.ror_id || v.name : "", cname: v?.name || "" });
  const institution = filters.college
    ? { ror_id: isRorId(filters.college) ? filters.college : undefined, name: params.get("cname") || filters.college }
    : null;

  // Debounced keyword search.
  useEffect(() => {
    if (q === filters.q) return undefined;
    const t = setTimeout(() => setFilter("q", q.trim()), 400);
    return () => clearTimeout(t);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [q]);

  const key = params.toString();
  useEffect(() => {
    let cancelled = false;
    setState((s) => ({ ...s, status: "loading" }));
    getExplore({ ...filters, page }).then(
      (d) => !cancelled && setState({ status: "ok", data: d, error: "" }),
      (e) => !cancelled && setState({ status: "error", data: null, error: e.message })
    );
    return () => {
      cancelled = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [key, retry]);

  const thisYear = new Date().getFullYear();
  const options = useMemo(() => {
    if (!opts) return null;
    const any = (label) => ({ value: "", label });
    return {
      country: [any("Any country"), ...COUNTRY_OPTIONS],
      branch: [any("Any branch"), ...opts.branches.map((b) => ({ value: b, label: b }))],
      venue: [any("Any venue"), ...opts.venues.map((v) => ({ value: v.id, label: v.name }))],
      year: [any("Any year"), ...Array.from({ length: 11 }, (_, i) => String(thisYear + 1 - i)).map((y) => ({ value: y, label: y }))],
    };
  }, [opts, thisYear]);

  const active = FILTERS.some((k) => filters[k]);
  const goPage = (n) => {
    const next = new URLSearchParams(params);
    if (n > 1) next.set("page", String(n));
    else next.delete("page");
    setParams(next);
    window.scrollTo({ top: 0, behavior: "smooth" });
  };

  const papers = state.data?.papers || [];
  return (
    <div className="mx-auto max-w-6xl px-4 py-10 sm:px-5 sm:py-14">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div>
          <p className="label-caps">Student papers</p>
          <h1 className="mt-2 text-xl">What students like you got published</h1>
          <p className="mt-2 text-base text-ink-2">
            Accepted papers added by students and early-career researchers on Nivaya, newest first. Filter by
            institution, country or branch to see where people like you published.
          </p>
        </div>
        <a href="#leaderboard" className="flex min-h-11 items-center text-sm font-medium text-accent-600 hover:underline lg:hidden">
          Institution leaderboard
        </a>
      </div>

      <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_320px] lg:items-start">
        <div id="feed" className="grid min-w-0 scroll-mt-4 gap-4">
          <div className="grid gap-2">
            <InputGroup>
              <InputGroupAddon>
                <Search aria-hidden="true" />
              </InputGroupAddon>
              <InputGroupInput
                aria-label="Search paper titles"
                placeholder="Topic keyword, e.g. federated learning"
                value={q}
                onChange={(e) => setQ(e.target.value)}
                maxLength={80}
              />
            </InputGroup>
            {options && (
              <div className="grid grid-cols-2 gap-2 sm:grid-cols-3">
                <InstitutionPicker
                  id="filter-college"
                  value={institution}
                  onChange={pickInstitution}
                  allowTyped={false}
                  placeholder="Any institution"
                  clearLabel="Any institution"
                  className={`col-span-2 sm:col-span-1 ${filters.college ? "border-ink" : ""}`}
                />
                {[
                  ["country", "Search countries…"],
                  ["branch", "Search branches…"],
                  ["venue", "Search venues…"],
                  ["year", "Year…"],
                ].map(([k, search]) => (
                  <Combobox
                    key={k}
                    id={`filter-${k}`}
                    options={options[k]}
                    value={filters[k]}
                    onChange={(v) => setFilter(k, v)}
                    placeholder={options[k][0].label}
                    searchPlaceholder={search}
                    emptyText="No match."
                    className={filters[k] ? "border-ink" : ""}
                  />
                ))}
              </div>
            )}
            {active && (
              <div>
                <Button
                  variant="ghost"
                  size="sm"
                  className="-ml-2 text-ink-2"
                  onClick={() => {
                    setQ("");
                    setParams(new URLSearchParams());
                  }}
                >
                  <X /> Clear filters
                </Button>
              </div>
            )}
          </div>

          <Card>
            <CardContent>
              {state.status === "loading" && !state.data ? (
                <FeedSkeleton />
              ) : state.status === "error" ? (
                <div role="alert" className="py-4">
                  <p className="font-semibold text-ink">We couldn't load papers.</p>
                  <p className="mt-1 text-sm text-ink-2">{state.error}</p>
                  <Button variant="outline" size="sm" className="mt-3" onClick={() => setRetry((n) => n + 1)}>
                    Try again
                  </Button>
                </div>
              ) : papers.length === 0 ? (
                <div className="py-6 text-center">
                  <p className="font-medium text-ink">{active ? "No papers match these filters." : "No papers yet."}</p>
                  <p className="mt-1 text-sm text-ink-2">
                    Published something?{" "}
                    <Link to="/settings#papers" className="font-medium text-accent-600 underline">
                      Add it to your profile
                    </Link>
                    .
                  </p>
                </div>
              ) : (
                <ul className={`divide-y divide-rule ${state.status === "loading" ? "opacity-60" : ""}`}>
                  {papers.map((p) => (
                    <FeedItem key={p.id} paper={p} />
                  ))}
                </ul>
              )}
            </CardContent>
          </Card>

          {(page > 1 || state.data?.has_more) && (
            <nav className="flex items-center justify-between" aria-label="Pagination">
              <Button variant="outline" disabled={page <= 1} onClick={() => goPage(page - 1)}>
                <ChevronLeft /> Previous
              </Button>
              <span className="data text-sm text-ink-2">Page {page}</span>
              <Button variant="outline" disabled={!state.data?.has_more} onClick={() => goPage(page + 1)}>
                Next <ChevronRight />
              </Button>
            </nav>
          )}
        </div>

        <aside className="lg:sticky lg:top-4">
          <Leaderboard
            activeCollege={filters.college}
            country={filters.country}
            onPickCollege={(c) => {
              const key = c.ror_id || c.college;
              pickInstitution(filters.college === key ? null : { ror_id: c.ror_id, name: c.college });
              // On phones the board sits under the feed: bring the filtered list into view.
              document.getElementById("feed")?.scrollIntoView({ behavior: "smooth", block: "start" });
            }}
          />
        </aside>
      </div>
    </div>
  );
}
