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
    body = <Skeleton className="h-72 w-full" />;
  } else if (state.status === "missing") {
    body = (
      <div className="py-16 text-center">
        <h1 className="text-xl font-semibold text-slate-900">Venue not found</h1>
        <Button asChild variant="outline" className="mt-6">
          <Link to="/explore">Explore papers</Link>
        </Button>
      </div>
    );
  } else if (state.status === "error") {
    body = <p className="py-16 text-center text-sm text-destructive">{state.error}</p>;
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
                <ul className="divide-y divide-slate-100">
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
              <p className="text-sm text-slate-600">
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
    <div className="mx-auto max-w-2xl px-4 py-8 sm:py-12">
      <Link to="/explore" className="mb-4 inline-block text-sm text-slate-600 hover:underline">
        ← Explore
      </Link>
      {body}
    </div>
  );
}
