import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { getVenue } from "@/api.js";
import { Button } from "@/components/ui/button.jsx";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card.jsx";
import { Skeleton } from "@/components/ui/skeleton.jsx";
import VenueCard from "@/components/VenueCard.jsx";
import ReportDialog from "@/components/ReportDialog.jsx";
import FeedItem from "@/components/explore/FeedItem.jsx";

export default function Venue() {
  const { id } = useParams();
  const [state, setState] = useState({ status: "loading", data: null, error: "" });
  const [reportOpen, setReportOpen] = useState(false);
  const [reload, setReload] = useState(0);

  useEffect(() => {
    let cancelled = false;
    getVenue(id).then(
      (d) => !cancelled && setState({ status: "ok", data: d, error: "" }),
      (e) => !cancelled && setState({ status: e.status === 404 ? "missing" : "error", data: null, error: e.message })
    );
    return () => {
      cancelled = true;
    };
  }, [id, reload]);

  const d = state.data;
  useEffect(() => {
    document.title = d ? `${d.venue.name} · Nivaya` : "Venue · Nivaya";
  }, [d]);

  let body;
  if (state.status === "loading") {
    body = (
      <div className="grid gap-3 rounded-md border-t-2 border-rule-strong bg-surface p-5 shadow-record" aria-busy="true" aria-label="Loading venue">
        <Skeleton className="h-3 w-40" />
        <Skeleton className="h-7 w-4/5" />
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-full" />
        <Skeleton className="h-3 w-2/3" />
      </div>
    );
  } else if (state.status === "missing") {
    body = (
      <div className="py-12">
        <p className="label-caps">Not in our list</p>
        <h1 className="mt-2 text-xl">We don't have this venue.</h1>
        <p className="mt-3 text-base text-ink-2">
          It may have been removed after a recheck, or the link is wrong. Paste your abstract to find venues we have
          checked.
        </p>
        <Button asChild className="mt-6">
          <Link to="/app">Find a venue</Link>
        </Button>
      </div>
    );
  } else if (state.status === "error") {
    body = (
      <div role="alert" className="border-l-2 border-bad bg-bad-soft px-4 py-3">
        <p className="font-semibold text-ink">We couldn't load this venue.</p>
        <p className="mt-1 text-sm text-ink-2">{state.error}</p>
        <Button variant="outline" size="sm" className="mt-3" onClick={() => setReload((n) => n + 1)}>
          Try again
        </Button>
      </div>
    );
  } else {
    body = (
      <div className="grid gap-6">
        <VenueCard v={d.venue} stats={d.stats} onReport={() => setReportOpen(true)} isPage />
        <Card>
          <CardHeader>
            <CardTitle>Students published here</CardTitle>
          </CardHeader>
          <CardContent>
            {d.papers.length ? (
              <>
                <ul className="divide-y divide-rule">
                  {d.papers.map((p) => (
                    <FeedItem key={p.id} paper={p} showVenue={false} />
                  ))}
                </ul>
                <Button asChild variant="link" className="mt-3 px-0">
                  <Link to={`/explore?venue=${encodeURIComponent(d.venue.id)}`}>
                    See all papers at this venue <ArrowRight />
                  </Link>
                </Button>
              </>
            ) : (
              <p className="text-sm text-ink-2">
                No student papers listed here yet.{" "}
                <Link to="/settings#papers" className="font-medium text-accent-600 underline">
                  Published here? Add it to your profile
                </Link>
                .
              </p>
            )}
          </CardContent>
        </Card>
        <ReportDialog
          open={reportOpen}
          venueId={d.venue.id}
          onOpenChange={setReportOpen}
          onReported={() => setReload((n) => n + 1)}
        />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:py-12">
      <Link to="/explore" className="mb-3 inline-flex min-h-11 items-center text-sm text-ink-2 hover:underline">
        ← Student papers
      </Link>
      {body}
    </div>
  );
}
