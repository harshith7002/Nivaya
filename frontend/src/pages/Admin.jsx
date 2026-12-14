import PageSkeleton from "@/components/PageSkeleton.jsx";
import { useCallback, useEffect, useState } from "react";
import { BadgeCheck, Eye, EyeOff } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { adminListReports, adminSetHidden } from "@/api.js";
import { Badge } from "@/components/ui/badge.jsx";
import { Button } from "@/components/ui/button.jsx";
import AdminNav from "@/components/AdminNav.jsx";

const OUTCOME_CLS = {
  accepted: "bg-ok-soft text-ok",
  rejected: "bg-bad-soft text-bad",
  withdrawn: "bg-paper-deep text-ink-2",
};

function ReportRow({ r, onToggle, busy }) {
  return (
    <li className={`rounded-lg border p-4 ${r.hidden ? "border-dashed border-rule-strong bg-paper-deep opacity-75" : "border-rule bg-surface"}`}>
      <div className="flex flex-wrap items-start justify-between gap-2">
        <div className="min-w-0">
          <p className="font-medium text-ink">
            {r.venue_name || "Unknown venue"} <span className="font-normal text-ink-3">· {r.year}</span>
          </p>
          <div className="mt-1 flex flex-wrap items-center gap-1.5">
            <Badge className={OUTCOME_CLS[r.outcome]}>{r.outcome}</Badge>
            {r.verification === "verified_author" ? (
              <Badge variant="outline" className="text-ok">
                <BadgeCheck /> Verified author
              </Badge>
            ) : r.verification === "doi_found" ? (
              <Badge variant="outline" className="text-warn">DOI found</Badge>
            ) : (
              <Badge variant="outline">Self-reported</Badge>
            )}
            {r.hidden && <Badge variant="destructive">Hidden</Badge>}
          </div>
        </div>
        <Button variant={r.hidden ? "outline" : "destructive"} size="sm" disabled={busy} onClick={() => onToggle(r)}>
          {r.hidden ? <Eye /> : <EyeOff />}
          {r.hidden ? "Unhide" : "Hide"}
        </Button>
      </div>
      <dl className="mt-3 grid grid-cols-2 gap-x-4 gap-y-1 text-sm sm:grid-cols-4">
        <div>
          <dt className="text-xs text-ink-3">Review</dt>
          <dd className="data text-ink">{r.review_weeks != null ? `${r.review_weeks} wk` : "–"}</dd>
        </div>
        <div>
          <dt className="text-xs text-ink-3">Fee</dt>
          <dd className="data text-ink">{r.fee_inr != null ? `₹${r.fee_inr.toLocaleString("en-IN")}` : "–"}</dd>
        </div>
        <div className="col-span-2">
          <dt className="text-xs text-ink-3">College</dt>
          <dd className="truncate">{r.college || "–"}</dd>
        </div>
      </dl>
      {r.comment && <p className="mt-2 rounded-lg bg-paper-deep px-3 py-2 text-sm text-ink-2">“{r.comment}”</p>}
      <p className="mt-2 break-all text-xs text-ink-3">
        #{r.id} · {r.reporter_email || r.user_id} · {new Date(r.created_at).toLocaleString("en-IN")}
        {r.link && (
          <>
            {" · "}
            <a href={r.link} target="_blank" rel="noopener noreferrer" className="text-accent-600 underline">
              link
            </a>
          </>
        )}
      </p>
    </li>
  );
}

export default function Admin() {
  const { user, profile, token, loading } = useAuth();
  const [rows, setRows] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(null);
  const [showHidden, setShowHidden] = useState(true);

  const load = useCallback(() => {
    if (!token) return;
    adminListReports(token).then((d) => setRows(d.reports), (e) => setError(e.message));
  }, [token]);
  useEffect(() => {
    if (profile?.is_admin) load();
  }, [profile?.is_admin, load]);

  async function toggle(r) {
    setBusy(r.id);
    try {
      const { report } = await adminSetHidden(token, r.id, !r.hidden);
      setRows((rs) => rs.map((x) => (x.id === r.id ? { ...x, hidden: report.hidden } : x)));
    } catch (e) {
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  let body;
  if (loading || (user && !profile && !error)) body = <PageSkeleton />;
  else if (!user) body = <p className="text-sm text-ink-2">Sign in with an admin account to moderate reports.</p>;
  else if (!profile?.is_admin) body = <p className="text-sm text-ink-2">This page is for Nivaya admins only.</p>;
  else if (!rows) body = <p className="text-sm text-ink-2">{error || "Loading reports…"}</p>;
  else {
    const visible = showHidden ? rows : rows.filter((r) => !r.hidden);
    body = (
      <>
        <div className="flex flex-wrap items-center justify-between gap-2">
          <p className="text-sm text-ink-2">
            {rows.length} reports · {rows.filter((r) => r.hidden).length} hidden
          </p>
          <label className="inline-flex items-center gap-2 text-sm text-ink-2">
            <input type="checkbox" checked={showHidden} onChange={(e) => setShowHidden(e.target.checked)} />
            Show hidden
          </label>
        </div>
        {error && <p className="mt-3 text-sm text-destructive">{error}</p>}
        {visible.length ? (
          <ul className="mt-4 grid gap-3">
            {visible.map((r) => (
              <ReportRow key={r.id} r={r} onToggle={toggle} busy={busy === r.id} />
            ))}
          </ul>
        ) : (
          <p className="mt-4 text-sm text-ink-2">No reports yet.</p>
        )}
      </>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-8 sm:py-12">
      <AdminNav current="reports" />
      <h1 className="text-xl">Moderate reports</h1>
      <p className="mt-1 mb-6 text-sm text-ink-2">
        Hidden reports are excluded from venue stats immediately. Nothing is deleted.
      </p>
      {body}
    </div>
  );
}
