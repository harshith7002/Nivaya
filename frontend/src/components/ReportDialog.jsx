import { Skeleton } from "@/components/ui/skeleton.jsx";
import { useEffect, useMemo, useState } from "react";
import { BadgeCheck, CircleCheck } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { getReportOptions, submitReport } from "@/api.js";
import { Button } from "@/components/ui/button.jsx";
import { Input } from "@/components/ui/input.jsx";
import { Label } from "@/components/ui/label.jsx";
import { Textarea } from "@/components/ui/textarea.jsx";
import { RadioGroup, RadioGroupItem } from "@/components/ui/radio-group.jsx";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/components/ui/dialog.jsx";
import Combobox from "@/components/Combobox.jsx";
import Field from "@/components/Field.jsx";

export const PENDING_REPORT_KEY = "nivaya:pendingReport";
const OTHER = "other";
const COMMENT_MAX = 300;
const OUTCOME_LABELS = { accepted: "Accepted", rejected: "Rejected", withdrawn: "Withdrawn" };

function SignInPrompt({ venueId }) {
  const { signIn, enabled } = useAuth();
  if (!enabled) {
    return <p className="text-sm text-muted-foreground">Sign-in isn't set up on this server yet.</p>;
  }
  return (
    <div className="grid gap-3">
      <p className="text-sm text-muted-foreground">
        Sign in with Google to report. Each student can report once per venue per year, which keeps the numbers
        honest. Only totals are shown publicly, never your name.
      </p>
      <Button
        size="lg"
        onClick={() => {
          try {
            sessionStorage.setItem(PENDING_REPORT_KEY, venueId || OTHER);
          } catch {
            /* ignore */
          }
          signIn();
        }}
      >
        Sign in with Google to continue
      </Button>
    </div>
  );
}

function ReportForm({ initialVenueId, onDone }) {
  const { token, profile } = useAuth();
  const [opts, setOpts] = useState(null);
  const [loadError, setLoadError] = useState("");
  const [form, setForm] = useState({
    venue_id: initialVenueId || "",
    venue_other: "",
    year: String(new Date().getFullYear()),
    outcome: "",
    review_weeks: "",
    fee_inr: "",
    college: "",
    college_other: "",
    link: "",
    comment: "",
  });
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ state: "idle", msg: "" });

  useEffect(() => {
    getReportOptions().then((o) => {
      setOpts(o);
      // Start from the college saved on the profile, if any.
      const saved = profile?.college;
      if (saved) {
        setForm((f) =>
          f.college ? f : o.colleges.includes(saved) ? { ...f, college: saved } : { ...f, college: "other", college_other: saved }
        );
      }
    }, (e) => setLoadError(e.message));
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  const venueOptions = useMemo(
    () => (opts ? [...opts.venues.map((v) => ({ value: v.id, label: v.name })), { value: OTHER, label: "Other (not listed)" }] : []),
    [opts]
  );
  const collegeOptions = useMemo(
    () => (opts ? [...opts.colleges.map((c) => ({ value: c, label: c })), { value: OTHER, label: "Other (type it)" }] : []),
    [opts]
  );
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: typeof v === "string" ? v : v.target.value }));

  async function submit(e) {
    e.preventDefault();
    const local = {};
    if (!form.venue_id) local.venue = "Pick a venue, or Other.";
    if (!form.outcome) local.outcome = "Choose an outcome.";
    if (Object.keys(local).length) {
      setErrors(local);
      return;
    }
    setErrors({});
    setStatus({ state: "saving", msg: "" });
    try {
      const body = {
        ...form,
        year: Number(form.year),
        review_weeks: form.review_weeks === "" ? null : Number(form.review_weeks),
        fee_inr: form.fee_inr === "" ? null : Number(form.fee_inr),
      };
      const { report } = await submitReport(token, body);
      setStatus({ state: "done", msg: "" });
      onDone?.(report);
    } catch (err) {
      setErrors(err.fields || {});
      setStatus({ state: "error", msg: err.message });
    }
  }

  if (loadError)
    return (
      <p role="alert" className="border-l-2 border-bad bg-bad-soft px-3 py-2 text-sm text-ink-2">
        We couldn't load the form. {loadError}
      </p>
    );
  if (!opts)
    return (
      <div className="grid gap-3" aria-busy="true" aria-label="Loading form">
        {[0, 1, 2, 3].map((i) => (
          <Skeleton key={i} className="h-11 w-full sm:h-9" />
        ))}
      </div>
    );

  return (
    <form onSubmit={submit} className="grid min-w-0 gap-4" noValidate>
      <Field id="rep-venue" label="Venue" error={errors.venue}>
        <Combobox
          id="rep-venue"
          options={venueOptions}
          value={form.venue_id}
          onChange={set("venue_id")}
          placeholder="Choose a conference or journal"
          searchPlaceholder="Search venues…"
          invalid={!!errors.venue}
        />
        {form.venue_id === OTHER && (
          <Input
            aria-label="Venue name"
            placeholder="Full venue name"
            value={form.venue_other}
            onChange={set("venue_other")}
            maxLength={200}
          />
        )}
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="rep-year" label="Year" error={errors.year}>
          <Input
            id="rep-year"
            type="number"
            inputMode="numeric"
            min={opts.min_year}
            max={opts.max_year}
            value={form.year}
            onChange={set("year")}
          />
        </Field>
        <Field id="rep-weeks" label="Review time (weeks)" hint="Submission to decision" error={errors.review_weeks}>
          <Input
            id="rep-weeks"
            type="number"
            inputMode="decimal"
            min={0}
            max={104}
            placeholder="e.g. 8"
            value={form.review_weeks}
            onChange={set("review_weeks")}
          />
        </Field>
      </div>

      <div className="grid gap-1.5">
        <Label id="rep-outcome-label">Outcome</Label>
        <RadioGroup
          aria-labelledby="rep-outcome-label"
          value={form.outcome}
          onValueChange={set("outcome")}
          className="flex flex-wrap gap-x-5 gap-y-2"
        >
          {opts.outcomes.map((o) => (
            <div key={o} className="flex items-center gap-2">
              <RadioGroupItem value={o} id={`rep-outcome-${o}`} />
              <Label htmlFor={`rep-outcome-${o}`} className="font-normal">
                {OUTCOME_LABELS[o] || o}
              </Label>
            </div>
          ))}
        </RadioGroup>
        {errors.outcome && <p className="text-xs text-destructive" role="alert">{errors.outcome}</p>}
      </div>

      <Field id="rep-fee" label="Total fee paid (₹)" hint="Registration or APC. Enter 0 if free." error={errors.fee_inr}>
        <Input
          id="rep-fee"
          type="number"
          inputMode="numeric"
          min={0}
          placeholder="e.g. 8500"
          value={form.fee_inr}
          onChange={set("fee_inr")}
        />
      </Field>

      <Field id="rep-college" label="College (optional)" error={errors.college}>
        <Combobox
          id="rep-college"
          options={collegeOptions}
          value={form.college}
          onChange={set("college")}
          placeholder="Choose your college"
          searchPlaceholder="Search colleges…"
          invalid={!!errors.college}
        />
        {form.college === OTHER && (
          <Input
            aria-label="College name"
            placeholder="College name"
            value={form.college_other}
            onChange={set("college_other")}
            maxLength={150}
          />
        )}
      </Field>

      <Field
        id="rep-link"
        label="DOI, IEEE Xplore or arXiv link (optional)"
        hint="If Crossref lists you (your Google name) as an author of this DOI, your report is marked Verified author."
        error={errors.link}
      >
        <Input id="rep-link" placeholder="10.1109/… or https://…" value={form.link} onChange={set("link")} maxLength={500} />
      </Field>

      <Field
        id="rep-comment"
        label="Comment (optional)"
        hint={`${form.comment.length}/${COMMENT_MAX} · Shown only to moderators for now.`}
        error={errors.comment}
      >
        <Textarea
          id="rep-comment"
          rows={3}
          maxLength={COMMENT_MAX}
          placeholder="Anything other students should know: reviewer quality, hidden fees, delays…"
          value={form.comment}
          onChange={set("comment")}
        />
      </Field>

      {status.state === "error" && (
        <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">
          {status.msg}
        </p>
      )}

      <DialogFooter>
        <Button type="submit" size="lg" disabled={status.state === "saving"} className="w-full sm:w-auto">
          {status.state === "saving" ? "Saving…" : "Submit report"}
        </Button>
      </DialogFooter>
    </form>
  );
}

function Thanks({ report, onClose }) {
  return (
    <div className="grid gap-4 py-2 text-center">
      <CircleCheck className="mx-auto size-10 text-ok" />
      <div>
        <p className="font-medium text-foreground">Thanks, your report is saved.</p>
        <p className="mt-1 text-sm text-muted-foreground">
          {report.verification === "verified_author" ? (
            <span className="inline-flex items-center gap-1 text-ok">
              <BadgeCheck className="size-4" /> Verified author: Crossref lists you on this DOI.
            </span>
          ) : report.verification === "doi_found" ? (
            "DOI found on Crossref, but your name isn't in its author list, so it counts as not verified."
          ) : (
            "Marked as self-reported."
          )}{" "}
          Venue stats appear once 3 students have reported.
        </p>
      </div>
      <Button variant="outline" onClick={onClose}>
        Close
      </Button>
    </div>
  );
}

export default function ReportDialog({ open, onOpenChange, venueId, onReported }) {
  const { user, loading } = useAuth();
  const [saved, setSaved] = useState(null);

  useEffect(() => {
    if (open) setSaved(null);
  }, [open, venueId]);

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="overflow-x-hidden sm:max-w-lg [&>*]:min-w-0">
        <DialogHeader>
          <DialogTitle>Report your result</DialogTitle>
          <DialogDescription>
            Help other students see real acceptance rates, review times and fees.
          </DialogDescription>
        </DialogHeader>
        {saved ? (
          <Thanks report={saved} onClose={() => onOpenChange(false)} />
        ) : loading ? null : user ? (
          <ReportForm
            key={venueId || "none"}
            initialVenueId={venueId}
            onDone={(r) => {
              setSaved(r);
              onReported?.(r);
            }}
          />
        ) : (
          <SignInPrompt venueId={venueId} />
        )}
      </DialogContent>
    </Dialog>
  );
}
