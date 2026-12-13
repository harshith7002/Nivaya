import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Lock, Pencil } from "lucide-react";
import { useAuth } from "@/auth/AuthProvider.jsx";
import { getProfile } from "@/api.js";
import { Avatar, AvatarFallback, AvatarImage } from "@/components/ui/avatar.jsx";
import { Button } from "@/components/ui/button.jsx";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card.jsx";
import { Skeleton } from "@/components/ui/skeleton.jsx";
import PaperList from "@/components/profile/PaperList.jsx";
import ShareProfile from "@/components/profile/ShareProfile.jsx";
import { GitHubIcon, LinkedInIcon } from "@/components/profile/BrandIcons.jsx";

function initials(name, username) {
  const parts = (name || username || "").split(/\s+/).filter(Boolean);
  return parts.slice(0, 2).map((p) => p[0].toUpperCase()).join("") || "?";
}

function Stat({ n, label }) {
  return (
    <div className="rounded-lg bg-slate-50 px-3 py-2 text-center">
      <p className="text-lg font-semibold text-slate-900">{n}</p>
      <p className="text-xs text-slate-600">{label}</p>
    </div>
  );
}

function LoadingState() {
  return (
    <div className="grid gap-4" aria-busy="true" aria-label="Loading profile">
      <div className="flex items-center gap-4">
        <Skeleton className="size-20 rounded-full" />
        <div className="grid flex-1 gap-2">
          <Skeleton className="h-7 w-48" />
          <Skeleton className="h-4 w-64 max-w-full" />
        </div>
      </div>
      <Skeleton className="h-40 w-full" />
    </div>
  );
}

export default function Profile() {
  const { username } = useParams();
  const { token, loading: authLoading, profile: me } = useAuth();
  const [state, setState] = useState({ status: "loading", data: null, error: "" });

  useEffect(() => {
    if (authLoading) return undefined; // wait so owners get their private view
    let cancelled = false;
    setState({ status: "loading", data: null, error: "" });
    getProfile(username, token).then(
      (d) => !cancelled && setState({ status: "ok", data: d.profile, error: "" }),
      (e) => !cancelled && setState({ status: e.status === 404 ? "missing" : "error", data: null, error: e.message })
    );
    return () => {
      cancelled = true;
    };
  }, [username, token, authLoading, me?.username, me?.is_private, me?.hide_college, me?.hide_rejected]);

  const p = state.data;
  useEffect(() => {
    document.title = p ? `${p.full_name || p.username} · Nivaya` : "Profile · Nivaya";
  }, [p]);

  let body;
  if (state.status === "loading") body = <LoadingState />;
  else if (state.status === "missing") {
    body = (
      <div className="py-16 text-center">
        <h1 className="text-xl font-semibold text-slate-900">Profile not found</h1>
        <p className="mt-2 text-sm text-slate-600">This profile doesn't exist or is private.</p>
        <Button asChild variant="outline" className="mt-6">
          <Link to="/">Go home</Link>
        </Button>
      </div>
    );
  } else if (state.status === "error") {
    body = <p className="py-16 text-center text-sm text-destructive">{state.error}</p>;
  } else {
    const sub = [p.college, p.branch, p.grad_year && `Class of ${p.grad_year}`].filter(Boolean);
    body = (
      <div className="grid gap-6">
        {p.is_owner && p.is_private && (
          <div className="flex items-start gap-2 rounded-lg border border-amber-200 bg-amber-50 px-3 py-2.5 text-sm text-amber-900">
            <Lock className="mt-0.5 size-4 shrink-0" aria-hidden="true" />
            <p>
              Your profile is private. Only you can see this page.{" "}
              <Link to="/settings" className="font-medium underline">
                Change in settings
              </Link>
            </p>
          </div>
        )}

        <section className="flex flex-col gap-4 sm:flex-row sm:items-center">
          <Avatar className="size-20 text-2xl">
            {p.avatar_url && <AvatarImage src={p.avatar_url} alt="" referrerPolicy="no-referrer" />}
            <AvatarFallback className="bg-accent-50 text-2xl font-semibold text-accent-700">{initials(p.full_name, p.username)}</AvatarFallback>
          </Avatar>
          <div className="min-w-0 flex-1">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{p.full_name || p.username}</h1>
            <p className="text-sm text-slate-500">@{p.username}</p>
            {sub.length > 0 && <p className="mt-1 text-slate-700">{sub.join(" · ")}</p>}
            {(p.linkedin_url || p.github_url) && (
              <div className="mt-2 flex gap-3">
                {p.linkedin_url && (
                  <a href={p.linkedin_url} target="_blank" rel="noopener noreferrer me" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-[#0a66c2]">
                    <LinkedInIcon className="size-4" /> LinkedIn
                  </a>
                )}
                {p.github_url && (
                  <a href={p.github_url} target="_blank" rel="noopener noreferrer me" className="inline-flex items-center gap-1.5 text-sm text-slate-600 hover:text-slate-900">
                    <GitHubIcon className="size-4" /> GitHub
                  </a>
                )}
              </div>
            )}
          </div>
          {p.is_owner && (
            <Button asChild variant="outline" className="self-start sm:self-center">
              <Link to="/settings">
                <Pencil /> Edit profile
              </Link>
            </Button>
          )}
        </section>

        <div className="grid grid-cols-3 gap-2 sm:max-w-md">
          <Stat n={p.counts.papers} label={p.counts.papers === 1 ? "paper" : "papers"} />
          <Stat n={p.counts.accepted} label="accepted" />
          <Stat n={p.counts.verified} label="verified author" />
        </div>

        {!p.is_private && <ShareProfile username={p.username} name={p.full_name} />}

        <Card>
          <CardHeader>
            <CardTitle>Papers</CardTitle>
          </CardHeader>
          <CardContent>
            {p.papers.length ? (
              <PaperList papers={p.papers} />
            ) : (
              <p className="text-sm text-slate-600">
                No papers listed yet.
                {p.is_owner && (
                  <>
                    {" "}
                    <Link to="/settings#papers" className="font-medium text-accent-600 underline">
                      Add your first paper
                    </Link>
                  </>
                )}
              </p>
            )}
            <p className="mt-4 border-t border-slate-100 pt-3 text-xs text-slate-500">
              Links only, no PDFs. "Verified author" means Crossref lists this student as an author of the DOI.
            </p>
          </CardContent>
        </Card>
      </div>
    );
  }

  return <div className="mx-auto max-w-3xl px-4 py-8 sm:py-12">{body}</div>;
}
