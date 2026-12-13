// Direction B, "Precise tool". Dev-only mock: hero + one result card.
// IBM Plex Sans (text) + IBM Plex Mono (data). High-contrast navy on white, amber accent, dense grid.
import "@fontsource/ibm-plex-sans/400.css";
import "@fontsource/ibm-plex-sans/500.css";
import "@fontsource/ibm-plex-sans/600.css";
import "@fontsource/ibm-plex-mono/400.css";
import "@fontsource/ibm-plex-mono/500.css";
import { LogoMark } from "@/components/brand/Logo.jsx";
import { COPY, STATS, VENUE } from "./content.js";

const sans = { fontFamily: "'IBM Plex Sans', system-ui, sans-serif" };
const mono = { fontFamily: "'IBM Plex Mono', ui-monospace, monospace" };

function Label({ children }) {
  return (
    <span style={mono} className="text-[12px] font-medium uppercase tracking-[0.06em] text-[#55607a]">
      {children}
    </span>
  );
}

function Row({ label, children }) {
  return (
    <div className="grid grid-cols-[6.5rem_1fr] items-baseline gap-3 border-t border-[#dfe4ee] py-2">
      <Label>{label}</Label>
      <div className="text-[14px] text-[#0f1a30]">{children}</div>
    </div>
  );
}

function Mark({ ok }) {
  if (ok === true) return <span className="text-[#1d7a4f]" aria-label="Passes">✓</span>;
  if (ok === false) return <span className="text-[#b42318]" aria-label="Fails">✕</span>;
  return <span className="text-[#a15c00]" aria-label="Check yourself">!</span>;
}

function ResultRow() {
  const v = VENUE;
  return (
    <article className="rounded-[4px] border border-[#c9d1e0] bg-white">
      <header className="flex items-center justify-between gap-3 border-b border-[#c9d1e0] bg-[#f4f6fa] px-4 py-2">
        <span style={mono} className="text-[12px] text-[#55607a]">
          #01 · FIT {v.fit}/100
        </span>
        <span
          style={mono}
          className="inline-flex items-center gap-1.5 rounded-[3px] bg-[#e3f2ea] px-2 py-0.5 text-[12px] font-medium text-[#145c3b]"
        >
          <span className="size-1.5 rounded-full bg-[#1d7a4f]" aria-hidden="true" />
          RISK: LOW
        </span>
      </header>

      <div className="px-4 pb-4 pt-3">
        <h3 className="text-[17px] font-semibold leading-snug text-[#0f1a30]">
          {v.name} <span className="font-normal text-[#55607a]">({v.short})</span>
        </h3>
        <p className="mt-0.5 text-[13px] text-[#55607a]">
          {v.kind} · {v.publisher} · matched: {v.matched.join(", ")}
        </p>

        <div className="mt-3">
          <Row label="Indexed">
            <span style={mono} className="text-[13px]">
              {v.indexing.join(" · ")}
            </span>
          </Row>
          <Row label="Fee">{v.fees}</Row>
          <Row label="Deadline">{v.deadline}</Row>
          <Row label="Reports">
            <span style={mono} className="flex flex-wrap gap-x-5 gap-y-1 text-[13px]">
              <span>
                <b className="font-medium">{v.stats.reports}</b> <span className="text-[#55607a]">n</span>
              </span>
              <span>
                <b className="font-medium">{Math.round(v.stats.accepted * 100)}%</b> <span className="text-[#55607a]">acc.</span>
              </span>
              <span>
                <b className="font-medium">{v.stats.reviewWeeks}</b> <span className="text-[#55607a]">wk</span>
              </span>
            </span>
          </Row>
          <div className="border-t border-[#dfe4ee] pt-2">
            <Label>Signals</Label>
            <ul className="mt-1.5 space-y-1 text-[13px] leading-snug text-[#0f1a30]">
              {v.reasons.map((r) => (
                <li key={r.text} style={mono} className="grid grid-cols-[1rem_1fr] gap-1.5">
                  <Mark ok={r.ok} />
                  <span>{r.text}</span>
                </li>
              ))}
            </ul>
          </div>
        </div>
      </div>
      <footer style={mono} className="border-t border-[#c9d1e0] px-4 py-2 text-[11.5px] text-[#55607a]">
        checked {STATS.checked} · src {v.source} · signals, not a verdict
      </footer>
    </article>
  );
}

export default function MockB() {
  return (
    <div style={sans} className="min-h-screen bg-white text-[#0f1a30]">
      <header className="border-b border-[#c9d1e0]">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-2.5">
          <a href="#" className="flex items-center gap-2">
            <LogoMark className="size-7" />
            <span className="text-[17px] font-semibold tracking-[-0.01em]">Nivaya</span>
          </a>
          <span style={mono} className="hidden text-[12px] text-[#55607a] md:block">
            {STATS.venues} venues · data checked {STATS.checked}
          </span>
          <nav className="flex items-center gap-1 text-[14px] font-medium">
            <a href="#" className="hidden min-h-11 items-center px-3 text-[#33405c] hover:text-[#0f1a30] sm:flex">
              Explore
            </a>
            <a href="#" className="flex min-h-11 items-center px-3 text-[#33405c] hover:text-[#0f1a30]">
              Sign in
            </a>
          </nav>
        </div>
      </header>

      <main className="mx-auto grid max-w-6xl gap-10 px-4 pb-14 pt-8 sm:pt-14 lg:grid-cols-[minmax(0,1fr)_minmax(0,29rem)] lg:gap-12">
        <section>
          <Label>{COPY.eyebrow}</Label>
          <h1 className="mt-3 text-[2.15rem] font-semibold leading-[1.08] tracking-[-0.025em] sm:text-[3.1rem]">
            {COPY.headline}
          </h1>
          <p className="mt-4 max-w-[36rem] text-[16px] leading-relaxed text-[#33405c]">{COPY.sub}</p>

          {/* The form starts here: the abstract box is the hero's call to action. */}
          <div className="mt-7 rounded-[4px] border border-[#0f1a30] bg-white">
            <div className="flex items-center justify-between border-b border-[#c9d1e0] px-3 py-1.5">
              <Label>Your abstract</Label>
              <span style={mono} className="text-[12px] text-[#55607a]">
                0 / 1500
              </span>
            </div>
            <p className="min-h-20 px-3 py-2.5 text-[14px] text-[#6b7590]">
              e.g. An ESP32 soil-moisture sensor network that predicts irrigation needs with a random forest, tested on three
              farms near Nashik…
            </p>
            <div className="flex flex-col gap-2 border-t border-[#c9d1e0] p-2 sm:flex-row sm:items-center sm:justify-between">
              <span style={mono} className="px-1 text-[12px] text-[#55607a]">
                branch: CSE · budget: any · within: 3 mo
              </span>
              <a
                href="#"
                className="inline-flex min-h-11 items-center justify-center rounded-[3px] bg-[#f6ab2e] px-5 text-[14px] font-semibold text-[#0f1a30] hover:bg-[#ec9514]"
              >
                {COPY.cta} →
              </a>
            </div>
          </div>
          <p className="mt-2 text-[13px] text-[#55607a]">{COPY.note}</p>

          <dl style={mono} className="mt-8 grid grid-cols-3 divide-x divide-[#c9d1e0] border-y border-[#c9d1e0] text-[#0f1a30]">
            {[
              [STATS.venues, "venues"],
              [STATS.scopus, "Scopus"],
              [STATS.wos, "WoS"],
            ].map(([n, label]) => (
              <div key={label} className="px-3 py-2.5 first:pl-0">
                <dt className="text-[11.5px] uppercase tracking-[0.06em] text-[#55607a]">{label}</dt>
                <dd className="text-[22px] font-medium leading-tight">{n}</dd>
              </div>
            ))}
          </dl>
        </section>

        <section aria-label="A sample result">
          <div className="mb-2 flex items-baseline justify-between">
            <Label>Sample result</Label>
            <span style={mono} className="hidden text-[12px] text-[#55607a] sm:inline">
              abstract: IoT · smart grid
            </span>
          </div>
          <ResultRow />
          <p className="mt-2 text-[13px] text-[#55607a]">
            ✓ passes · ! check yourself · ✕ predatory signal
          </p>
        </section>
      </main>
    </div>
  );
}
