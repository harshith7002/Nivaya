import { useEffect, useMemo, useState } from "react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { addPaper, getReportOptions } from "@/api.js";
import { Button } from "@/components/ui/button.jsx";
import { Input } from "@/components/ui/input.jsx";
import { Label } from "@/components/ui/label.jsx";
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

const OTHER = "other";
const OUTCOMES = { accepted: "Accepted", rejected: "Rejected", withdrawn: "Withdrawn" };
const EMPTY = { link: "", title: "", venue_id: "", venue_other: "", year: String(new Date().getFullYear()), outcome: "accepted" };

export default function AddPaperDialog({ open, onOpenChange, onAdded }) {
  const { token } = useAuth();
  const [opts, setOpts] = useState(null);
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ state: "idle", msg: "" });

  useEffect(() => {
    if (!open) return;
    setForm(EMPTY);
    setErrors({});
    setStatus({ state: "idle", msg: "" });
    getReportOptions().then(setOpts, (e) => setStatus({ state: "error", msg: e.message }));
  }, [open]);

  const venueOptions = useMemo(
    () => (opts ? [...opts.venues.map((v) => ({ value: v.id, label: v.name })), { value: OTHER, label: "Other (not listed)" }] : []),
    [opts]
  );
  const set = (k) => (v) => setForm((f) => ({ ...f, [k]: typeof v === "string" ? v : v.target.value }));

  async function submit(e) {
    e.preventDefault();
    if (!form.venue_id) {
      setErrors({ venue: "Pick a venue, or Other." });
      return;
    }
    setErrors({});
    setStatus({ state: "saving", msg: "" });
    try {
      const { paper } = await addPaper(token, { ...form, year: Number(form.year) });
      onAdded?.(paper);
      onOpenChange(false);
    } catch (err) {
      setErrors(err.fields || {});
      setStatus({ state: "error", msg: err.message });
    }
  }

  return (
    <Dialog open={open} onOpenChange={onOpenChange}>
      <DialogContent className="max-h-[90dvh] overflow-x-hidden overflow-y-auto sm:max-w-lg [&>*]:min-w-0">
        <DialogHeader>
          <DialogTitle>Add a paper</DialogTitle>
          <DialogDescription>Links only, no PDFs. Your profile shows the title, venue, year and outcome.</DialogDescription>
        </DialogHeader>
        {!opts ? (
          <p className="py-6 text-center text-sm text-muted-foreground">{status.msg || "Loading…"}</p>
        ) : (
          <form onSubmit={submit} className="grid min-w-0 gap-4" noValidate>
            <Field
              id="paper-link"
              label="DOI, IEEE Xplore or arXiv link"
              hint="With a DOI we fill in the title from Crossref, and check that you're listed as an author."
              error={errors.link}
            >
              <Input id="paper-link" placeholder="10.1109/… or https://…" value={form.link} onChange={set("link")} maxLength={500} />
            </Field>
            <Field id="paper-title" label="Title" hint="Optional if you gave a DOI." error={errors.title}>
              <Input id="paper-title" value={form.title} onChange={set("title")} maxLength={300} />
            </Field>
            <Field id="paper-venue" label="Venue" error={errors.venue}>
              <Combobox
                id="paper-venue"
                options={venueOptions}
                value={form.venue_id}
                onChange={set("venue_id")}
                placeholder="Choose a conference or journal"
                searchPlaceholder="Search venues…"
                invalid={!!errors.venue}
              />
              {form.venue_id === OTHER && (
                <Input aria-label="Venue name" placeholder="Full venue name" value={form.venue_other} onChange={set("venue_other")} maxLength={200} />
              )}
            </Field>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field id="paper-year" label="Year" error={errors.year}>
                <Input id="paper-year" type="number" inputMode="numeric" value={form.year} onChange={set("year")} />
              </Field>
              <div className="grid gap-1.5">
                <Label id="paper-outcome-label">Outcome</Label>
                <RadioGroup
                  aria-labelledby="paper-outcome-label"
                  value={form.outcome}
                  onValueChange={set("outcome")}
                  className="flex flex-wrap gap-x-4 gap-y-2 pt-2"
                >
                  {Object.entries(OUTCOMES).map(([v, label]) => (
                    <div key={v} className="flex items-center gap-2">
                      <RadioGroupItem value={v} id={`paper-outcome-${v}`} />
                      <Label htmlFor={`paper-outcome-${v}`} className="font-normal">
                        {label}
                      </Label>
                    </div>
                  ))}
                </RadioGroup>
              </div>
            </div>
            {status.state === "error" && (
              <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">
                {status.msg}
              </p>
            )}
            <DialogFooter>
              <Button type="submit" size="lg" disabled={status.state === "saving"} className="w-full sm:w-auto">
                {status.state === "saving" ? "Checking Crossref…" : "Add paper"}
              </Button>
            </DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  );
}
