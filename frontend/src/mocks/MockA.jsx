// Direction A, "Academic editorial". Dev-only mock: hero + one result card.
// Source Serif 4 (display) + Instrument Sans (text). Paper off-white, ink navy, one saffron accent.
import "@fontsource-variable/source-serif-4/opsz.css";
import "@fontsource-variable/instrument-sans/wght.css";
import { LogoMark } from "@/components/brand/Logo.jsx";
import { COPY, STATS, VENUE } from "./content.js";

const serif = { fontFamily: "'Source Serif 4 Variable', Georgia, serif" };
const sans = { fontFamily: "'Instrument Sans Variable', system-ui, sans-serif" };

function SmallCaps({ children, className = "" }) {
  return <span className={`text-[13px] font-semibold uppercase tracking-[0.12em] ${className}`}>{children}</span>;
}

function Leader({ label, children }) {
  // A catalogue-card row: label ..... value. On phones it stacks.
  return (
    <div className="grid gap-0.5 py-2.5 sm:grid-cols-[9rem_1fr] sm:gap-4">
      <dt className="text-[13px] font-semibold uppercase tracking-[0.1em] text-[#5b6478]">{label}</dt>
      <dd className="text-[15px] text-[#13203a]">{children}</dd>
    </div>
  );
}

function RecordCard() {
  const v = VENUE;
  return (
    <article className="relative border-t-2 border-[#13203a] bg-white px-5 pb-5 pt-4 shadow-[0_1px_0_#e6e0d2,0_12px_32px_-18px_rgba(19,32,58,0.35)] sm:px-7">
      <div className="flex items-baseline justify-between gap-3 border-b border-[#e6e0d2] pb-3">
        <SmallCaps className="text-[#5b6478]">
          {v.kind} · {v.publisher}
        </SmallCaps>
        <span className="inline-flex items-center gap-1.5 text-[13px] font-semibold text-[#1f6b4a]">
          <span className="size-2.5 rounded-[2px] bg-[#1f6b4a]" aria-hidden="true" />
          Low risk
        </span>
      </div>

      <h3 style={serif} className="mt-4 text-[1.6rem] font-semibold leading-[1.15] tracking-[-0.01em] text-[#13203a]">
        {v.name} <span className="font-normal italic text-[#5b6478]">({v.short})</span>
      </h3>
      <p className="mt-1.5 text-[15px] text-[#3d475c]">
        Matches your abstract on <em style={serif} className="text-[1.05em]">{v.matched.join(" and ")}</em>.
      </p>

      <dl className="mt-4 divide-y divide-dotted divide-[#d9d2c2] border-y border-[#e6e0d2]">
        <Leader label="Indexed in">{v.indexing.join(", ")}</Leader>
        <Leader label="Fees">{v.fees}</Leader>
        <Leader label="Deadline">{v.deadline}</Leader>
        <Leader label="Students say">
          {v.stats.reports} reports · {Math.round(v.stats.accepted * 100)}% accepted · ~{v.stats.reviewWeeks} weeks to a decision
        </Leader>
      </dl>

      <section className="mt-4" aria-label="Why we rate it this way">
        <SmallCaps className="text-[#5b6478]">Why we say low risk</SmallCaps>
        <ol className="mt-2 space-y-1.5 text-[15px] leading-snug text-[#13203a]">
          {v.reasons.map((r, i) => (
            <li key={r.text} className="grid grid-cols-[1.25rem_1fr] gap-1">
              <sup style={serif} className="pt-2 text-[12px] font-semibold text-[#a95a0c]">
                {i + 1}
              </sup>
              <span>{r.text}</span>
            </li>
          ))}
        </ol>
      </section>

      <p style={serif} className="mt-4 border-t border-[#e6e0d2] pt-3 text-[13px] italic text-[#5b6478]">
        Checked {STATS.checked}. Source: {v.source}. Risk signals, not a verdict: confirm on the official site.
      </p>
    </article>
  );
}

export default function MockA() {
  return (
    <div style={sans} className="min-h-screen bg-[#faf7f0] text-[#13203a]">
      <header className="border-b border-[#e6e0d2]">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-5 py-3">
          <a href="#" className="flex items-center gap-2.5">
            <LogoMark className="size-8" />
            <span style={serif} className="text-[1.35rem] font-semibold tracking-[-0.01em]">
              Nivaya
            </span>
          </a>
          <nav className="flex items-center gap-1 text-[15px]">
            <a href="#" className="hidden min-h-11 items-center px-3 text-[#3d475c] hover:text-[#13203a] sm:flex">
              Explore papers
            </a>
            <a href="#" className="flex min-h-11 items-center px-3 text-[#3d475c] hover:text-[#13203a]">
              Sign in
            </a>
          </nav>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-12 px-5 pb-16 pt-10 sm:pt-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,30rem)] lg:gap-16">
        <section>
          <SmallCaps className="text-[#a95a0c]">{COPY.eyebrow}</SmallCaps>
          <h1
            style={serif}
            className="mt-4 text-[2.2rem] font-semibold leading-[1.06] tracking-[-0.02em] sm:text-[3.6rem]"
          >
            {COPY.headline}
          </h1>
          <p className="mt-5 max-w-[36rem] text-[1.075rem] leading-relaxed text-[#3d475c]">{COPY.sub}</p>
          <div className="mt-8 flex flex-col gap-3 sm:flex-row sm:items-center">
            <a
              href="#"
              className="inline-flex min-h-12 items-center justify-center rounded-[6px] bg-[#f6ab2e] px-6 text-[15px] font-semibold text-[#13203a] hover:bg-[#ec9514]"
            >
              {COPY.cta}
            </a>
            <a href="#" className="inline-flex min-h-12 items-center justify-center px-2 text-[15px] font-medium underline decoration-[#d9d2c2] underline-offset-4 hover:decoration-[#13203a]">
              {COPY.secondary}
            </a>
          </div>
          <p className="mt-3 text-[13px] text-[#5b6478]">{COPY.note}</p>

          <dl className="mt-12 grid grid-cols-3 border-y border-[#13203a]/80 sm:max-w-[34rem]">
            {[
              [STATS.venues, "venues checked by hand"],
              [STATS.scopus, "indexed in Scopus"],
              [STATS.wos, "in Web of Science"],
            ].map(([n, label], i) => (
              <div key={label} className={`py-3 ${i ? "border-l border-[#e6e0d2] pl-4" : "pr-4"}`}>
                <dt className="sr-only">{label}</dt>
                <dd style={serif} className="text-[2rem] font-semibold leading-none">
                  {n}
                </dd>
                <dd className="mt-1.5 text-[13px] leading-tight text-[#5b6478]">{label}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-label="A sample result">
          <SmallCaps className="text-[#5b6478]">A sample result, for an IoT smart-grid abstract</SmallCaps>
          <div className="mt-3">
            <RecordCard />
          </div>
        </section>
      </main>
    </div>
  );
}
