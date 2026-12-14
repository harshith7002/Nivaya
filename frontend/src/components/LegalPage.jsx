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
    <section className="mt-10 border-t border-rule pt-6">
      <h2 className="text-lg">{title}</h2>
      <div className="mt-3 space-y-3 text-base text-ink-2">{children}</div>
    </section>
  );
}

export function List({ children }) {
  return <ul className="list-disc space-y-2 pl-5 marker:text-ink-3">{children}</ul>;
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
    <article className="mx-auto max-w-2xl px-4 py-12 sm:py-16">
      <p className="label-caps">Last updated {updated}</p>
      <h1 className="mt-3 text-xl sm:text-2xl">{title}</h1>
      <p className="mt-6 font-serif text-lg font-normal leading-snug text-ink">{intro}</p>
      {children}
    </article>
  );
}
