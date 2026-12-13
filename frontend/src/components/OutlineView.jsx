import { useState } from "react";

const SECTIONS = [
  ["introduction", "1. Introduction"],
  ["related_work_queries", "2. Related work: what to search"],
  ["method", "3. Method"],
  ["experiments", "4. Experiments"],
  ["expected_results", "5. Expected results (hypotheses, not findings)"],
  ["conclusion", "6. Conclusion"],
];

export function useCopy() {
  const [copied, setCopied] = useState("");
  async function copy(text, key) {
    try {
      await navigator.clipboard.writeText(text);
    } catch {
      const ta = document.createElement("textarea");
      ta.value = text;
      document.body.appendChild(ta);
      ta.select();
      document.execCommand("copy");
      ta.remove();
    }
    setCopied(key);
    setTimeout(() => setCopied(""), 2000);
  }
  return [copied, copy];
}

function download(markdown) {
  const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = "nivaya-paper-outline.md";
  a.click();
  URL.revokeObjectURL(url);
}

const scholar = (q) => `https://scholar.google.com/scholar?q=${encodeURIComponent(q)}`;

export default function OutlineView({ outline, markdown }) {
  const [copied, copy] = useCopy();
  if (!outline) {
    return (
      <p className="rounded-xl border border-amber-200 bg-amber-50 p-4 text-sm text-amber-800">
        We couldn't generate the outline this time. Your venue matches above are still valid. Try again in a
        minute for the outline.
      </p>
    );
  }
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 sm:p-6">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h2 className="text-lg font-semibold text-slate-900">Your paper outline</h2>
        <div className="flex gap-2">
          <button
            onClick={() => copy(markdown, "md")}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            {copied === "md" ? "Copied ✓" : "Copy Markdown"}
          </button>
          <button
            onClick={() => download(markdown)}
            className="rounded-lg border border-slate-300 px-3 py-1.5 text-sm font-medium text-slate-700 hover:bg-slate-50"
          >
            Download .md
          </button>
        </div>
      </div>

      <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-slate-500">Title options</h3>
      <ul className="mt-2 space-y-1.5">
        {outline.title_options.map((t) => (
          <li key={t} className="font-medium text-slate-900">
            {t}
          </li>
        ))}
      </ul>

      <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-slate-500">Abstract skeleton</h3>
      <p className="mt-2 text-sm leading-relaxed text-slate-700">{outline.abstract_skeleton}</p>

      {SECTIONS.map(([key, title]) =>
        outline[key]?.length ? (
          <div key={key}>
            <h3 className="mt-5 text-sm font-semibold uppercase tracking-wide text-slate-500">{title}</h3>
            <ul className="mt-2 list-disc space-y-1 pl-5 text-sm text-slate-700">
              {outline[key].map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ) : null
      )}

      <h3 className="mt-6 text-sm font-semibold uppercase tracking-wide text-slate-500">
        Start your literature review on Google Scholar
      </h3>
      <ul className="mt-2 space-y-1.5">
        {outline.scholar_queries.map((q) => (
          <li key={q}>
            <a
              href={scholar(q)}
              target="_blank"
              rel="noopener noreferrer"
              className="text-sm text-accent-600 hover:underline"
            >
              {q} ↗
            </a>
          </li>
        ))}
      </ul>
    </div>
  );
}
