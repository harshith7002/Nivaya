import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight } from "lucide-react";
import { joinWaitlist } from "../api.js";
import { Button } from "@/components/ui/button.jsx";
import HeroPreview from "@/components/landing/HeroPreview.jsx";
import TrustStrip from "@/components/landing/TrustStrip.jsx";
import RedFlags from "@/components/landing/RedFlags.jsx";

const STEPS = [
  {
    title: "Paste your idea",
    body: "A few lines about your project or your draft abstract. Pick your branch, budget and deadline.",
  },
  {
    title: "Get matched venues",
    body: "We match your keywords against a curated list of IEEE, Springer, Elsevier and other venues popular with Indian students. Nothing is made up by AI.",
  },
  {
    title: "Check the risk, start writing",
    body: "Every venue shows risk signals with reasons. You also get a paper outline and Google Scholar queries for your literature review.",
  },
];

const BADGES = [
  {
    dot: "bg-emerald-500",
    label: "Green",
    text: "Known publisher and indexing we've checked. Still confirm on the official site.",
  },
  {
    dot: "bg-amber-400",
    label: "Yellow",
    text: "Something is missing or unverified. Check before you pay anything.",
  },
  {
    dot: "bg-red-500",
    label: "Red",
    text: "Predatory signals, such as guaranteed acceptance in days, fake impact factors, or high fees with no indexing.",
  },
];

const FAQ = [
  {
    q: "Is Nivaya free?",
    a: "Yes, the venue finder and outline are free while we're in early access.",
  },
  {
    q: "Where do the venues come from?",
    a: "From a hand-curated list of real conferences, proceedings series and journals. The AI only reads your idea and pulls out keywords and writes your outline. It never suggests venues, so it can't invent fake ones.",
  },
  {
    q: "Does a green badge mean my paper will be indexed in Scopus?",
    a: "No. A badge is a set of risk signals, not a guarantee or a legal verdict. Indexing can change year to year, and conferences can lose sponsorship. Always confirm on the official site and, for Scopus, on Scopus's own source list.",
  },
  {
    q: "What is a predatory journal or conference?",
    a: "A venue that charges fees but skips real peer review. Common signs are acceptance in 24 to 72 hours, guaranteed publication, impact factors from unrecognised agencies, and fees with no real indexing. Papers there can hurt your profile and are often rejected by universities.",
  },
  {
    q: "Why does it say 'Check site' for deadlines?",
    a: "We only show a deadline when we've confirmed it. Guessing a date could make you miss the real one.",
  },
  {
    q: "Do you store my project idea?",
    a: "No. Your idea is sent to our AI provider (Groq) to extract keywords and write the outline, and it isn't saved in our database. We store waitlist emails and, if you sign in with Google, your name, email and profile picture.",
  },
];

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
        msg: res.already
          ? "You're already on the list. We'll be in touch."
          : "You're on the list. We'll email you when new features land.",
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
        <input
          id="wl-email"
          type="email"
          required
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          placeholder="you@college.ac.in"
          className="w-full rounded-lg border border-slate-300 px-3 py-2.5 text-sm focus:border-accent-600 focus:outline-none focus:ring-2 focus:ring-accent-100"
        />
        <button
          disabled={state.status === "loading"}
          className="shrink-0 rounded-lg bg-saffron-400 px-4 py-2.5 text-sm font-semibold text-ink hover:bg-saffron-500 disabled:opacity-60"
        >
          {state.status === "loading" ? "Joining…" : "Join waitlist"}
        </button>
      </form>
      <p
        role="status"
        className={`mt-2 min-h-5 text-sm ${state.status === "error" ? "text-red-600" : "text-emerald-700"}`}
      >
        {state.msg}
      </p>
    </div>
  );
}

export default function Landing() {
  return (
    <>
      <section className="overflow-x-clip bg-gradient-to-b from-accent-50/70 to-white">
        <div className="mx-auto grid max-w-5xl gap-10 px-4 pb-14 pt-10 sm:pt-16 lg:grid-cols-[minmax(0,1.1fr)_minmax(0,1fr)] lg:items-center lg:gap-12">
          <div>
            <p className="text-sm font-medium text-accent-600">
              For B.Tech and M.Tech students in India
            </p>
            <h1 className="mt-3 text-3xl font-bold leading-tight tracking-tight text-ink sm:text-5xl lg:text-[2.85rem]">
              Find a legit place to publish your paper in 2 minutes
            </h1>
            <p className="mt-4 max-w-xl text-base text-slate-600 sm:text-lg">
              Paste your project idea. Get matching conferences and journals
              with clear risk signals, plus a ready paper outline. No predatory
              traps, no guesswork.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Button asChild className="h-11 px-5 text-sm shadow-sm">
                <Link to="/app">
                  Find venues for my idea <ArrowRight />
                </Link>
              </Button>
              <Button
                asChild
                variant="outline"
                className="h-11 px-5 text-sm font-semibold text-slate-700"
              >
                <a href="#how">How it works</a>
              </Button>
            </div>
          </div>
          <HeroPreview />
        </div>
      </section>

      <TrustStrip />

      <section id="how" className="border-y border-slate-100 bg-slate-50/60">
        <div className="mx-auto max-w-5xl px-4 py-14">
          <h2 className="text-xl font-semibold text-slate-900 sm:text-2xl">
            How it works
          </h2>
          <ol className="mt-6 grid gap-4 sm:grid-cols-3">
            {STEPS.map((s, i) => (
              <li
                key={s.title}
                className="rounded-xl border border-slate-200 bg-white p-5"
              >
                <span className="flex h-8 w-8 items-center justify-center rounded-full bg-accent-50 text-sm font-semibold text-accent-700">
                  {i + 1}
                </span>
                <h3 className="mt-3 font-semibold text-slate-900">{s.title}</h3>
                <p className="mt-1.5 text-sm text-slate-600">{s.body}</p>
              </li>
            ))}
          </ol>

          <h3 className="mt-12 font-semibold text-slate-900">
            What the badges mean
          </h3>
          <ul className="mt-3 space-y-2">
            {BADGES.map((b) => (
              <li
                key={b.label}
                className="flex items-start gap-3 text-sm text-slate-600"
              >
                <span
                  className={`mt-1.5 h-2.5 w-2.5 shrink-0 rounded-full ${b.dot}`}
                />
                <span>
                  <strong className="text-slate-800">{b.label}:</strong>{" "}
                  {b.text}
                </span>
              </li>
            ))}
          </ul>
        </div>
      </section>

      <RedFlags />

      <section className="border-t border-slate-100">
        <div className="mx-auto max-w-5xl px-4 py-14">
          <div className="max-w-xl">
            <h2 className="text-xl font-semibold text-slate-900 sm:text-2xl">
              Get early access to what's next
            </h2>
            <p className="mt-2 text-sm text-slate-600">
              Deadline alerts, formatting checks and reviewer-style feedback are
              on the way. Join the waitlist and we'll tell you when they're
              ready.
            </p>
            <Waitlist />
          </div>
        </div>
      </section>

      <section className="mx-auto max-w-5xl px-4 pb-6 pt-4">
        <h2 className="text-xl font-semibold text-slate-900 sm:text-2xl">
          Questions
        </h2>
        <div className="mt-4 divide-y divide-slate-200 border-y border-slate-200">
          {FAQ.map((f) => (
            <details key={f.q} className="group py-4">
              <summary className="flex cursor-pointer list-none items-center justify-between gap-4 font-medium text-slate-900">
                {f.q}
                <span className="text-slate-400 transition group-open:rotate-45">
                  +
                </span>
              </summary>
              <p className="mt-2 text-sm text-slate-600">{f.a}</p>
            </details>
          ))}
        </div>
      </section>
    </>
  );
}
