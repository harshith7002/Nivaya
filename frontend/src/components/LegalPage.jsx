import { useEffect } from "react";

export const SUPPORT_EMAIL = "support@nivaya.xyz";

export function Mail({ subject }) {
  const href = `mailto:${SUPPORT_EMAIL}${subject ? `?subject=${encodeURIComponent(subject)}` : ""}`;
  return (
    <a href={href} className="font-medium text-accent-600 underline underline-offset-2">
      {SUPPORT_EMAIL}
    </a>
  );
}

export function Section({ title, children }) {
  return (
    <section className="mt-8">
      <h2 className="text-lg font-semibold text-slate-900">{title}</h2>
      <div className="mt-2 space-y-3 text-[15px] leading-relaxed text-slate-700">{children}</div>
    </section>
  );
}

export function List({ children }) {
  return <ul className="list-disc space-y-1.5 pl-5">{children}</ul>;
}

export default function LegalPage({ title, updated, intro, children }) {
  useEffect(() => {
    document.title = `${title} · Nivaya`;
    window.scrollTo(0, 0);
    return () => {
      document.title = "Nivaya: find a legit place to publish your paper";
    };
  }, [title]);

  return (
    <article className="mx-auto max-w-2xl px-4 py-10 sm:py-14">
      <h1 className="text-2xl font-bold tracking-tight text-slate-900 sm:text-3xl">{title}</h1>
      <p className="mt-1 text-sm text-slate-500">Last updated: {updated}</p>
      <p className="mt-5 text-[15px] leading-relaxed text-slate-700">{intro}</p>
      {children}
    </article>
  );
}
