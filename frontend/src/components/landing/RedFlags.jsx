// "The email in your inbox": a typical predatory call for papers, annotated like a marked-up proof.
// The journal is made up on purpose; the tricks are the ones our rules look for (backend/risk.py).

import { useCurrency } from "@/lib/currency.jsx";

const NOTES = [
  {
    title: "A decision in 72 hours",
    body: "Real peer review takes weeks. If they can accept you in three days, nobody is reading your paper.",
  },
  {
    title: "An impact factor from nowhere",
    body: "Only Clarivate publishes the Journal Impact Factor. “International Impact Index” and its cousins sell numbers to whoever pays.",
  },
  {
    title: "Pay first, indexing “applied for”",
    body: (money) =>
      `You pay ${money(8500, "INR")}, the paper never shows up in Scopus or Web of Science, and your university or employer won't count it.`,
  },
  {
    title: "Indexed in Google Scholar",
    body: "Scholar lists almost anything on the web, so it proves nothing. Look for Scopus, Web of Science or IEEE Xplore instead.",
  },
];

function Mark({ n, children }) {
  return (
    <mark className="rounded-[2px] bg-bad-soft px-0.5 text-ink">
      {children}
      <sup className="data ml-0.5 text-xs font-medium text-bad">{n}</sup>
    </mark>
  );
}

export default function RedFlags() {
  const { money } = useCurrency();
  return (
    <section className="border-y border-rule bg-paper-deep" aria-labelledby="red-flags-heading">
      <div className="mx-auto max-w-6xl px-4 py-16 sm:px-5 sm:py-20">
        <p className="label-caps text-saffron-ink">Before you pay anyone</p>
        <h2 id="red-flags-heading" className="mt-3 max-w-2xl text-xl">
          You've probably had this email already.
        </h2>
        <p className="mt-3 max-w-2xl text-base text-ink-2">
          Final-year students get these every week. Here's one, marked up the way we read it. Nivaya runs the same
          checks on every venue it suggests.
        </p>

        <div className="mt-10 grid gap-8 lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1fr)] lg:gap-12">
          <figure className="min-w-0">
            <div className="rounded-md border border-rule-strong bg-surface shadow-record">
              <dl className="grid grid-cols-[4.5rem_1fr] gap-y-1 border-b border-rule px-4 py-3 text-sm sm:px-5">
                <dt className="text-ink-3">From</dt>
                <dd className="truncate text-ink">editor.ijrer@gmail.com</dd>
                <dt className="text-ink-3">Subject</dt>
                <dd className="font-semibold text-ink">Call for Papers: Vol 12, Issue 4. Fast publication</dd>
              </dl>
              <div className="space-y-3 px-4 py-4 text-sm leading-relaxed text-ink-2 sm:px-5">
                <p>Dear Researcher,</p>
                <p>
                  Greetings from the International Journal of Rapid Engineering Research (IJRER). We invite your
                  project or thesis for our upcoming issue. <Mark n={1}>Review decision within 72 hours</Mark>,
                  publication within one week.
                </p>
                <p>
                  <Mark n={2}>Impact Factor 7.82 (International Impact Index)</Mark>.{" "}
                  <Mark n={3}>APC only {money(8500, "INR")}, Scopus indexing applied for</Mark>.{" "}
                  <Mark n={4}>Indexed in Google Scholar</Mark>, Academia.edu and ResearchGate.
                </p>
                <p>E-certificate for all authors. Submit today, limited seats in this issue.</p>
                <p>
                  Regards,
                  <br />
                  Editorial Office, IJRER
                </p>
              </div>
            </div>
            <figcaption className="mt-2 font-serif text-sm italic text-ink-3">
              A made-up journal, written from the patterns students forward to us.
            </figcaption>
          </figure>

          <ol className="space-y-5">
            {NOTES.map((n, i) => (
              <li key={n.title} className="grid grid-cols-[1.75rem_1fr] border-t border-rule-strong pt-4">
                <span className="data text-sm font-medium text-bad" aria-hidden="true">
                  {i + 1}
                </span>
                <div>
                  <h3 className="font-sans text-base font-semibold tracking-normal">{n.title}</h3>
                  <p className="mt-1 text-sm text-ink-2">{typeof n.body === "function" ? n.body(money) : n.body}</p>
                </div>
              </li>
            ))}
            <li className="border-t-2 border-ink pt-4 text-sm text-ink-2">
              <span className="font-semibold text-ink">On Nivaya this one gets </span>
              <span className="inline-flex items-center gap-1.5 font-semibold text-bad">
                <span className="size-2.5 bg-bad" aria-hidden="true" />
                Predatory signals
              </span>
              <span>, with all four reasons written out.</span>
            </li>
          </ol>
        </div>
      </div>
    </section>
  );
}
