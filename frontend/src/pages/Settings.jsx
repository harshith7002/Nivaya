import { Skeleton } from "@/components/ui/skeleton.jsx";
import PageSkeleton from "@/components/PageSkeleton.jsx";
import InstitutionPicker, { institutionBody, institutionFromProfile } from "@/components/InstitutionPicker.jsx";
import { useEffect, useMemo, useState } from "react";
import { Link, useLocation } from "react-router-dom";
import { Check, ExternalLink, Plus, Trash2 } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { checkUsername, deletePaper, getMyPapers, getReportOptions, updateMe } from "@/api.js";
import { Button } from "@/components/ui/button.jsx";
import { Input } from "@/components/ui/input.jsx";
import { InputGroup, InputGroupAddon, InputGroupInput, InputGroupText } from "@/components/ui/input-group.jsx";
import { Label } from "@/components/ui/label.jsx";
import { Switch } from "@/components/ui/switch.jsx";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card.jsx";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
  AlertDialogTrigger,
} from "@/components/ui/alert-dialog.jsx";
import Combobox from "@/components/Combobox.jsx";
import Field from "@/components/Field.jsx";
import PaperList from "@/components/profile/PaperList.jsx";
import AddPaperDialog from "@/components/profile/AddPaperDialog.jsx";

const OTHER = "other";
const PRIVACY = [
  ["is_private", "Private profile", "Only you can see /u/your-name. Link previews show a generic card."],
  ["hide_college", "Hide my college", "Your college won't appear on your profile or its share image."],
  ["hide_rejected", "Hide rejected papers", "Rejected papers stay in your list here but aren't shown publicly."],
];

function suggestUsername(name, email) {
  const base = (name || (email || "").split("@")[0] || "")
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, "_")
    .replace(/^_+|_+$/g, "")
    .slice(0, 24);
  return base.length >= 3 ? base : "";
}

function fromList(value, list) {
  if (!value) return { pick: "", other: "" };
  return list.includes(value) ? { pick: value, other: "" } : { pick: OTHER, other: value };
}

function ProfileForm({ opts }) {
  const { token, profile, setProfile, user } = useAuth();
  const branch = fromList(profile.branch, opts.branches);
  const [form, setForm] = useState({
    username: profile.username || suggestUsername(profile.full_name, profile.email),
    branch: branch.pick,
    branch_other: branch.other,
    grad_year: profile.grad_year ? String(profile.grad_year) : "",
    linkedin_url: profile.linkedin_url || "",
    github_url: profile.github_url || "",
  });
  // Institution is sent only when changed, so an old profile's college isn't re-validated on every save.
  const [institution, setInstitution] = useState(() => institutionFromProfile(profile));
  const [institutionTouched, setInstitutionTouched] = useState(false);
  const [errors, setErrors] = useState({});
  const [status, setStatus] = useState({ state: "idle", msg: "" });
  const [nameCheck, setNameCheck] = useState(null); // {available, error}
  const set = (k) => (v) => {
    setForm((f) => ({ ...f, [k]: typeof v === "string" ? v : v.target.value }));
    setStatus({ state: "idle", msg: "" });
  };

  // Live username availability (debounced).
  useEffect(() => {
    const u = form.username.trim().toLowerCase();
    if (!u || u === profile.username) {
      setNameCheck(null);
      return undefined;
    }
    const t = setTimeout(() => {
      checkUsername(token, u).then(setNameCheck, () => setNameCheck(null));
    }, 400);
    return () => clearTimeout(t);
  }, [form.username, profile.username, token]);

  const branchOptions = useMemo(
    () => [...opts.branches.map((b) => ({ value: b, label: b })), { value: OTHER, label: "Other (type it)" }],
    [opts]
  );

  async function save(e) {
    e.preventDefault();
    const body = {
      ...form,
      grad_year: form.grad_year === "" ? null : Number(form.grad_year),
      ...(institutionTouched ? institutionBody(institution) : {}),
    };
    body.username = form.username.trim().toLowerCase();
    if (!body.username) delete body.username;
    setStatus({ state: "saving", msg: "" });
    try {
      const { profile: saved } = await updateMe(token, body);
      setProfile(saved);
      setInstitution(institutionFromProfile(saved));
      setInstitutionTouched(false);
      setErrors({});
      setNameCheck(null);
      setStatus({ state: "saved", msg: "" });
    } catch (err) {
      setErrors(err.fields || {});
      setStatus({ state: "error", msg: err.message });
    }
  }

  const usernameError = errors.username || (nameCheck && !nameCheck.available ? nameCheck.error : null);
  return (
    <form onSubmit={save} className="grid min-w-0 gap-4" noValidate>
      <Field
        id="set-username"
        label="Username"
        error={usernameError}
        hint={nameCheck?.available ? "Available." : "Lowercase letters, numbers and underscores."}
      >
        <InputGroup>
          <InputGroupAddon>
            <InputGroupText>nivaya.xyz/u/</InputGroupText>
          </InputGroupAddon>
          <InputGroupInput
            id="set-username"
            value={form.username}
            onChange={set("username")}
            autoCapitalize="none"
            autoCorrect="off"
            spellCheck={false}
            maxLength={30}
            aria-invalid={!!usernameError || undefined}
          />
          {nameCheck?.available && (
            <InputGroupAddon align="inline-end">
              <Check className="text-ok" aria-label="Available" />
            </InputGroupAddon>
          )}
        </InputGroup>
      </Field>

      <Field id="set-name" label="Name" hint="From your Google account. It's also the name we match against paper authors.">
        <Input id="set-name" value={profile.full_name || user?.email || ""} disabled />
      </Field>

      <Field id="set-college" label="University or college" error={errors.college}>
        <InstitutionPicker
          id="set-college"
          value={institution}
          onChange={(v) => {
            setInstitution(v);
            setInstitutionTouched(true);
            setStatus({ state: "idle", msg: "" });
          }}
          invalid={!!errors.college}
          clearLabel="No institution"
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field id="set-branch" label="Branch" error={errors.branch}>
          <Combobox
            id="set-branch"
            options={branchOptions}
            value={form.branch}
            onChange={set("branch")}
            placeholder="Choose your branch"
            searchPlaceholder="Search branches…"
            invalid={!!errors.branch}
          />
          {form.branch === OTHER && (
            <Input aria-label="Branch name" placeholder="Branch" value={form.branch_other} onChange={set("branch_other")} maxLength={30} />
          )}
        </Field>
        <Field id="set-grad" label="Graduation year" error={errors.grad_year}>
          <Input id="set-grad" type="number" inputMode="numeric" placeholder="e.g. 2027" value={form.grad_year} onChange={set("grad_year")} />
        </Field>
      </div>

      <Field id="set-linkedin" label="LinkedIn" error={errors.linkedin_url}>
        <Input id="set-linkedin" placeholder="linkedin.com/in/your-name" value={form.linkedin_url} onChange={set("linkedin_url")} maxLength={300} />
      </Field>
      <Field id="set-github" label="GitHub" error={errors.github_url}>
        <Input id="set-github" placeholder="github.com/you" value={form.github_url} onChange={set("github_url")} maxLength={300} />
      </Field>

      {status.state === "error" && (
        <p className="rounded-lg bg-destructive/10 px-3 py-2 text-sm text-destructive" role="alert">
          {status.msg}
        </p>
      )}
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" size="lg" disabled={status.state === "saving"}>
          {status.state === "saving" ? "Saving…" : "Save profile"}
        </Button>
        {status.state === "saved" && (
          <p className="text-sm text-ok" role="status">
            Saved.
          </p>
        )}
      </div>
    </form>
  );
}

function PrivacySettings() {
  const { token, profile, setProfile } = useAuth();
  const [busy, setBusy] = useState(null);
  const [error, setError] = useState("");

  async function toggle(key, value) {
    setBusy(key);
    setError("");
    setProfile({ ...profile, [key]: value }); // optimistic
    try {
      const { profile: saved } = await updateMe(token, { [key]: value });
      setProfile(saved);
    } catch (e) {
      setProfile({ ...profile, [key]: !value });
      setError(e.message);
    } finally {
      setBusy(null);
    }
  }

  return (
    <div className="grid gap-4">
      {PRIVACY.map(([key, label, hint]) => (
        <div key={key} className="flex items-start justify-between gap-4">
          <div>
            <Label htmlFor={`priv-${key}`}>{label}</Label>
            <p className="mt-0.5 text-xs text-muted-foreground">{hint}</p>
          </div>
          <Switch
            id={`priv-${key}`}
            checked={!!profile[key]}
            disabled={busy === key}
            onCheckedChange={(v) => toggle(key, v)}
          />
        </div>
      ))}
      {error && <p className="text-sm text-destructive">{error}</p>}
    </div>
  );
}

function PapersSection() {
  const { token } = useAuth();
  const [papers, setPapers] = useState(null);
  const [error, setError] = useState("");
  const [adding, setAdding] = useState(false);
  const [notice, setNotice] = useState("");

  useEffect(() => {
    getMyPapers(token).then((d) => setPapers(d.papers), (e) => setError(e.message));
  }, [token]);

  async function remove(id) {
    try {
      await deletePaper(token, id);
      setPapers((ps) => ps.filter((p) => p.id !== id));
      setNotice("");
    } catch (e) {
      setError(e.message);
    }
  }

  function added(paper) {
    setPapers((ps) => [paper, ...(ps || [])]);
    setNotice(
      paper.verification === "verified_author"
        ? `Added "${paper.title}". Crossref lists you as an author: Verified author.`
        : paper.verification === "doi_found"
          ? `Added "${paper.title}". The DOI exists, but your Google name isn't in its author list, so it shows as DOI found.`
          : `Added "${paper.title}" as self-reported.`
    );
  }

  return (
    <div className="grid gap-4">
      <div>
        <Button onClick={() => setAdding(true)}>
          <Plus /> Add paper
        </Button>
      </div>
      {notice && (
        <p className="rounded-lg bg-ok-soft px-3 py-2 text-sm text-ok" role="status">
          {notice}
        </p>
      )}
      {error && <p className="text-sm text-destructive">{error}</p>}
      {!papers ? (
        <div className="grid gap-2" aria-busy="true" aria-label="Loading papers">
          <Skeleton className="h-5 w-4/5" />
          <Skeleton className="h-3 w-1/3" />
        </div>
      ) : papers.length === 0 ? (
        <div className="border-l-2 border-saffron py-1 pl-3 text-sm text-ink-2">
          <p className="font-semibold text-ink">No papers yet.</p>
          <p className="mt-0.5">Add one with its DOI. If Crossref lists you as an author, it gets the Verified author mark.</p>
        </div>
      ) : (
        <PaperList
          papers={papers}
          renderAction={(p) => (
            <AlertDialog>
              <AlertDialogTrigger asChild>
                <Button variant="ghost" size="icon" aria-label={`Remove ${p.title}`} className="shrink-0 text-ink-3">
                  <Trash2 />
                </Button>
              </AlertDialogTrigger>
              <AlertDialogContent>
                <AlertDialogHeader>
                  <AlertDialogTitle>Remove this paper?</AlertDialogTitle>
                  <AlertDialogDescription>
                    "{p.title}" will disappear from your profile. You can add it again later.
                  </AlertDialogDescription>
                </AlertDialogHeader>
                <AlertDialogFooter>
                  <AlertDialogCancel>Cancel</AlertDialogCancel>
                  <AlertDialogAction variant="destructive" onClick={() => remove(p.id)}>
                    Remove
                  </AlertDialogAction>
                </AlertDialogFooter>
              </AlertDialogContent>
            </AlertDialog>
          )}
        />
      )}
      <AddPaperDialog open={adding} onOpenChange={setAdding} onAdded={added} />
    </div>
  );
}

export default function Settings() {
  const { enabled, loading, user, profile, signIn, error } = useAuth();
  const [opts, setOpts] = useState(null);
  const [optsError, setOptsError] = useState("");
  const { hash } = useLocation();

  useEffect(() => {
    document.title = "Your profile · Nivaya";
    getReportOptions().then(setOpts, (e) => setOptsError(e.message));
  }, []);
  useEffect(() => {
    if (hash === "#papers" && profile && opts) document.getElementById("papers")?.scrollIntoView({ behavior: "smooth" });
  }, [hash, profile, opts]);

  let body;
  if (!enabled) body = <p className="text-sm text-ink-2">Sign-in isn't set up on this server.</p>;
  else if (loading || (user && !profile && !error)) body = <PageSkeleton blocks={3} />;
  else if (!user) {
    body = (
      <Card>
        <CardHeader>
          <CardTitle>Sign in to build your profile</CardTitle>
          <CardDescription>
            One page with your papers and DOI links, ready to put on LinkedIn or your CV.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <Button size="lg" onClick={signIn}>
            Sign in with Google
          </Button>
        </CardContent>
      </Card>
    );
  } else if (!profile || !opts) {
    body =
      error || optsError ? (
        <div role="alert" className="border-l-2 border-bad bg-bad-soft px-4 py-3">
          <p className="font-semibold text-ink">We couldn't load your profile.</p>
          <p className="mt-1 text-sm text-ink-2">{error || optsError}</p>
          <Button variant="outline" size="sm" className="mt-3" onClick={() => window.location.reload()}>
            Try again
          </Button>
        </div>
      ) : (
        <PageSkeleton blocks={3} />
      );
  }
  else {
    body = (
      <div className="grid gap-6">
        <Card>
          <CardHeader>
            <CardTitle>Public profile</CardTitle>
            <CardDescription>
              {profile.username ? (
                <Link to={`/u/${profile.username}`} className="inline-flex items-center gap-1 text-accent-600 hover:underline">
                  nivaya.xyz/u/{profile.username} <ExternalLink className="size-3.5" aria-hidden="true" />
                </Link>
              ) : (
                "Pick a username to get a shareable page."
              )}
            </CardDescription>
          </CardHeader>
          <CardContent>
            <ProfileForm opts={opts} />
          </CardContent>
        </Card>

        <Card>
          <CardHeader>
            <CardTitle>Privacy</CardTitle>
            <CardDescription>Changes apply immediately.</CardDescription>
          </CardHeader>
          <CardContent>
            <PrivacySettings />
          </CardContent>
        </Card>

        <Card id="papers" className="scroll-mt-4">
          <CardHeader>
            <CardTitle>Papers</CardTitle>
            <CardDescription>Links only (DOI, IEEE Xplore or arXiv). Never upload PDFs; publishers own the copyright.</CardDescription>
          </CardHeader>
          <CardContent>
            <PapersSection />
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-2xl px-4 py-8 sm:py-12">
      <p className="label-caps">Settings</p>
      <h1 className="mt-2 mb-6 text-xl">Your profile</h1>
      {body}
    </div>
  );
}
