import { AlertTriangle, BadgeX, Clock, IndianRupee, Building2 } from "lucide-react";
import VenueCard from "@/components/VenueCard.jsx";
import { SAMPLE_BAD } from "./samples.js";

const FLAGS = [
  {
    icon: Clock,
    title: "“Decision in 3 days”",
    body: "Real peer review takes weeks. A promise of acceptance in days means nobody will really read your paper.",
  },
  {
    icon: BadgeX,
    title: "A made-up impact factor",
    body: "Only Clarivate publishes the Journal Impact Factor. Other “impact factors” are often sold to whoever pays.",
  },
  {
    icon: IndianRupee,
    title: "Fees, but no real indexing",
    body: "You pay, but the paper never appears in Scopus or Web of Science, so many universities and recruiters won't count it.",
  },
  {
    icon: Building2,
    title: "A publisher nobody knows",
    body: "No track record, no known society or publisher behind it, and often a name copied from a real journal.",
  },
];

/** "Not a predatory-journal trap": what a red-flag venue looks like on Nivaya, and why each flag matters. */
export default function RedFlags() {
  return (
    <section className="mx-auto max-w-5xl px-4 py-14" aria-labelledby="red-flags-heading">
      <div className="grid gap-8 lg:grid-cols-[minmax(0,1fr)_minmax(0,26rem)] lg:items-start">
        <div>
          <p className="flex items-center gap-2 text-sm font-medium text-red-700">
            <AlertTriangle className="size-4" aria-hidden="true" />
            Not a predatory-journal trap
          </p>
          <h2 id="red-flags-heading" className="mt-2 text-xl font-semibold text-slate-900 sm:text-2xl">
            We show you the red flags, and why they matter
          </h2>
          <p className="mt-2 max-w-xl text-sm text-slate-600">
            Predatory journals and conferences take your fee and skip real peer review. A paper there can hurt your
            profile, and you usually can't publish the same work anywhere else afterwards. Nivaya checks every venue
            against a watchlist and a set of rules, then tells you exactly what it found.
          </p>
          <ul className="mt-6 grid gap-4 sm:grid-cols-2">
            {FLAGS.map(({ icon: Icon, title, body }) => (
              <li key={title} className="flex gap-3">
                <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-red-50 text-red-700">
                  <Icon className="size-4" aria-hidden="true" />
                </span>
                <span>
                  <span className="block text-sm font-semibold text-slate-900">{title}</span>
                  <span className="mt-0.5 block text-sm text-slate-600">{body}</span>
                </span>
              </li>
            ))}
          </ul>
        </div>
        <figure>
          <VenueCard v={SAMPLE_BAD} sample className="border-red-200" />
          <figcaption className="mt-2 text-xs text-slate-500">
            A made-up example. These are the reasons our checks give for a red badge.
          </figcaption>
        </figure>
      </div>
    </section>
  );
}
