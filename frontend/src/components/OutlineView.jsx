import { ArrowUpRight, Check, Copy, Download } from "lucide-react";
import { Button } from "@/components/ui/button.jsx";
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

function CopyLabel({ done, idle }) {
  return (
    <>
      {done ? <Check className="text-ok" aria-hidden="true" /> : <Copy aria-hidden="true" />}
      <span aria-live="polite">{done ? "Copied" : idle}</span>
    </>
  );
}

const H3 = ({ children }) => <h3 className="label-caps mt-7 border-t border-rule pt-4">{children}</h3>;

export default function OutlineView({ outline, markdown }) {
  const [copied, copy] = useCopy();
  if (!outline) {
    return (
      <div role="status" className="border-l-2 border-saffron bg-surface px-4 py-3 text-sm text-ink-2">
        <p className="font-semibold text-ink">The outline didn't come through this time.</p>
        <p className="mt-1">Your venue matches above are fine. Run the check again in a minute to get the outline.</p>
      </div>
    );
  }
  return (
    <section className="rounded-md border-t-2 border-ink bg-surface px-4 pt-4 pb-6 shadow-record sm:px-7" aria-labelledby="outline-heading">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <p className="label-caps">A starting draft, not your paper</p>
          <h2 id="outline-heading" className="mt-1 text-lg">
            Paper outline
          </h2>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" size="sm" onClick={() => copy(markdown, "md")}>
            <CopyLabel done={copied === "md"} idle="Copy Markdown" />
          </Button>
          <Button variant="outline" size="sm" onClick={() => download(markdown)}>
            <Download aria-hidden="true" />
            Download .md
          </Button>
        </div>
      </div>

      <H3>Title options</H3>
      <ol className="mt-3 space-y-2">
        {outline.title_options.map((t, i) => (
          <li key={t} className="grid grid-cols-[1.25rem_1fr] font-serif text-base text-ink">
            <span className="data text-xs leading-7 text-saffron-ink" aria-hidden="true">
              {i + 1}
            </span>
            {t}
          </li>
        ))}
      </ol>

      <H3>Abstract skeleton</H3>
      <p className="mt-3 text-base text-ink-2">{outline.abstract_skeleton}</p>

      {SECTIONS.map(([key, title]) =>
        outline[key]?.length ? (
          <div key={key}>
            <H3>{title}</H3>
            <ul className="mt-3 list-disc space-y-1.5 pl-5 text-sm text-ink-2 marker:text-ink-3">
              {outline[key].map((item) => (
                <li key={item}>{item}</li>
              ))}
            </ul>
          </div>
        ) : null
      )}

      <H3>Start your literature review on Google Scholar</H3>
      <ul className="mt-2">
        {outline.scholar_queries.map((q) => (
          <li key={q}>
            <a
              href={scholar(q)}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex min-h-11 items-center gap-1 text-sm text-accent-600 hover:underline sm:min-h-8"
            >
              {q}
              <ArrowUpRight className="size-4 shrink-0" aria-hidden="true" />
              <span className="sr-only">(Google Scholar, opens in a new tab)</span>
            </a>
          </li>
        ))}
      </ul>
    </section>
  );
}
