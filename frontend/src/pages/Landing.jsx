import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { getHealth, joinWaitlist } from "../api.js";
import { Button } from "@/components/ui/button.jsx";
import { Input } from "@/components/ui/input.jsx";
import VenueCard from "@/components/VenueCard.jsx";
import RedFlags from "@/components/landing/RedFlags.jsx";
import { SAMPLE_GOOD } from "@/components/landing/samples.js";

import { useCurrency } from "@/lib/currency.jsx";

const RATINGS = [
  ["bg-ok", "Low risk", "Known publisher and indexing we could confirm. Still check this year's fees and deadline."],
  ["bg-saffron", "Check first", "Something we couldn't confirm. Read the reasons before you pay anything."],
  ["bg-bad", "Predatory signals", "Warning signs like the ones in that email. We'd avoid it."],
];

const FAQ = [
  {
    q: "Is it free?",
    a: "Yes. The venue finder and the outline are free while we're in early access, and you don't need to sign in to use them.",
  },
  {
    q: "Where do the venues come from?",
    a: "From a list we put together and check by hand: IEEE, Springer, Elsevier, ACM and other conferences, proceedings and journals. It covers the venues students in India publish in most, plus well-known international ones; the “Popular in India” switch narrows it to the first group. A language model reads your abstract to pull out keywords and draft your outline, but it never suggests venues, so it can't invent a fake one.",
  },
  {
    q: "Does “Low risk” mean my paper will be in Scopus?",
    a: "No. It's a set of signals, not a promise or a legal verdict. Indexing changes year to year and conferences can lose sponsorship. Confirm on the official site and, for Scopus, on Scopus's own source list.",
  },
  {
    q: "Why does the deadline often say “check site”?",
    a: "We only show a date once we've confirmed it. A guessed date could make you miss the real one.",
  },
  {
    q: "Do you keep my abstract?",
    a: "No. It's sent to our model provider (Groq) to extract keywords and write the outline, and it isn't saved in our database. If you sign in with Google we store your name, email and photo. The privacy page has the details.",
  },
];

/** Live numbers from /api/health. Skeleton while the free server wakes up; hidden if it never answers. */
function Stats() {
  const [h, setH] = useState(undefined);
  useEffect(() => {
    let alive = true;
    getHealth().then(
      (d) => alive && setH(Number.isInteger(d.venues) && d.venues > 0 ? d : null),
      () => alive && setH(null)
    );
    return () => {
      alive = false;
    };
  }, []);
  if (h === null) return null;
  const scopus = h?.indexed?.Scopus;
  // "118 venues · 72 verified Scopus-indexed". Scopus counts only venues whose indexing we've verified.
  return (
    <p className="mt-10 flex min-h-12 max-w-lg items-center border-y border-rule-strong py-3 text-sm text-ink-3" aria-busy={h === undefined}>
      {h === undefined ? (
        <span className="block h-5 w-64 animate-pulse rounded-sm bg-paper-deep" aria-hidden="true" />
      ) : (
        <span>
          <span className="data text-base text-ink">{h.venues}</span> venues
          {Number.isInteger(scopus) && scopus > 0 && (
            <>
              <span aria-hidden="true"> · </span>
              <span className="data text-base text-ink">{scopus}</span> verified Scopus-indexed
            </>
          )}
        </span>
      )}
    </p>
  );
}

function Waitlist() {
  const [email, setEmail] = useState("");
  const [state, setState] = useState({ status: "idle", msg: "" });

  async function submit(e) {
    e.preventDefault();
    setState({ status: "loading", msg: "" });
    try {
      const res = await joinWaitlist(email);
      setState({
        status: "done",
        msg: res.already ? "You're already on the list. We'll be in touch." : "Done. We'll email you when these land.",
      });
      setEmail("");
    } catch (err) {
      setState({ status: "error", msg: err.message });
    }
  }

  return (
    <div className="mt-5">
      <form onSubmit={submit} className="flex flex-col gap-2 sm:flex-row">
        <label htmlFor="wl-email" className="sr-only">
          Email address
        </label>
        <Input
          id="wl-email"
          type="email"
          required
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@university.edu"
        />
        <Button type="submit" disabled={state.status === "loading"} className="shrink-0">
          {state.status === "loading" ? "Adding you…" : "Tell me when it's ready"}
        </Button>
      </form>
      <p role="status" className={`mt-2 min-h-5 text-sm ${state.status === "error" ? "text-bad" : "text-ok"}`}>
        {state.msg}
      </p>
    </div>
  );
}

export default function Landing() {
  const { money } = useCurrency();
  return (
    <>
      <section className="mx-auto grid max-w-6xl gap-12 px-4 pt-10 pb-16 sm:px-5 sm:pt-16 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:gap-14 lg:pb-24">
        <div>
          <p className="label-caps text-saffron-ink">For students and early-career researchers</p>
          <h1 className="mt-4 text-2xl">Publish your project somewhere that actually counts.</h1>
          <p className="mt-6 max-w-xl text-base text-ink-2">
            Your university wants an indexed paper, and your inbox is full of journals promising acceptance in 3 days.
            Paste your abstract and we'll match it to real IEEE, Springer, Elsevier and ACM venues, with the warning
            signs spelled out, so you don't pay {money(8000, "INR")} to a journal nobody indexes.
          </p>
          <div className="mt-8 flex flex-col gap-4 sm:flex-row sm:items-center sm:gap-6">
            <Button asChild size="lg" className="px-6">
              <Link to="/app">Check my abstract</Link>
            </Button>
            <a
              href="#sample"
              className="flex min-h-11 items-center justify-center font-medium text-ink underline decoration-rule-strong decoration-1 underline-offset-4 hover:decoration-ink sm:justify-start"
            >
              See a sample result
            </a>
          </div>
          <p className="mt-3 text-sm text-ink-3">Free while in early access. Sign in only if you want to save results.</p>
          <Stats />
        </div>

        <figure id="sample" className="min-w-0 scroll-mt-6 lg:pt-1">
          <figcaption className="label-caps mb-3">A sample result, for an IoT smart-grid abstract</figcaption>
          <VenueCard v={SAMPLE_GOOD} rank={1} sample level={2} />
        </figure>
      </section>

      <RedFlags />

      <section className="mx-auto max-w-6xl px-4 py-16 sm:px-5 sm:py-20" aria-labelledby="ratings-heading">
        <div className="grid gap-10 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-14">
          <div>
            <p className="label-caps">How to read a result</p>
            <h2 id="ratings-heading" className="mt-3 text-xl">
              Three ratings, and the reasons are always shown.
            </h2>
            <p className="mt-3 text-base text-ink-2">
              We don't hide the logic behind a score. Every venue lists what we checked, where the data came from, and
              what students who submitted there reported.
            </p>
          </div>
          <dl className="border-t-2 border-ink">
            {RATINGS.map(([mark, label, text]) => (
              <div key={label} className="grid gap-1 border-b border-rule py-4 sm:grid-cols-[11rem_1fr] sm:gap-6">
                <dt className="flex items-center gap-2 font-semibold text-ink">
                  <span className={`size-2.5 ${mark}`} aria-hidden="true" />
                  {label}
                </dt>
                <dd className="text-sm text-ink-2">{text}</dd>
              </div>
            ))}
          </dl>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 sm:px-5" aria-labelledby="faq-heading">
        <div className="grid gap-10 border-t border-rule pt-16 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.3fr)] lg:gap-14">
          <div>
            <h2 id="faq-heading" className="text-xl">
              Questions people ask us
            </h2>
            <div className="mt-8 max-w-md border-l-2 border-saffron pl-4">
              <p className="font-serif text-lg font-semibold text-ink">Coming next</p>
              <p className="mt-1 text-sm text-ink-2">
                Deadline alerts, IEEE formatting checks and reviewer-style feedback on your draft.
              </p>
              <Waitlist />
            </div>
          </div>
          <div className="border-t-2 border-ink">
            {FAQ.map((f) => (
              <details key={f.q} className="group border-b border-rule">
                <summary className="flex min-h-14 cursor-pointer list-none items-center justify-between gap-4 py-3 font-serif text-lg font-semibold text-ink [&::-webkit-details-marker]:hidden">
                  {f.q}
                  <span
                    className="data shrink-0 text-lg text-ink-3 transition-transform group-open:rotate-45"
                    aria-hidden="true"
                  >
                    +
                  </span>
                </summary>
                <p className="pb-5 text-base text-ink-2">{f.a}</p>
              </details>
            ))}
          </div>
        </div>
      </section>
    </>
  );
}
