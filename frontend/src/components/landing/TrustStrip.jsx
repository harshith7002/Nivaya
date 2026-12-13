import { useEffect, useState } from "react";
import { getHealth } from "@/api.js";

/** Trust strip under the hero. The venue count comes from /api/health, so it's always the real number. */
export default function TrustStrip() {
  const [venues, setVenues] = useState(null);

  useEffect(() => {
    let alive = true;
    getHealth().then(
      (h) => alive && Number.isInteger(h.venues) && h.venues > 0 && setVenues(h.venues),
      () => {} // backend asleep or offline: show the label without a number
    );
    return () => {
      alive = false;
    };
  }, []);

  const items = [
    venues ? (
      <>
        <strong className="font-semibold text-white">{venues}</strong> curated venues
      </>
    ) : (
      "Curated venues"
    ),
    "IEEE · Springer · Elsevier",
    "Scopus-indexed checks",
    "Built for Indian B.Tech/M.Tech",
  ];

  return (
    <div className="bg-ink">
      <ul className="mx-auto grid max-w-5xl grid-cols-2 gap-x-4 gap-y-2 px-4 py-4 text-sm text-accent-100 sm:flex sm:flex-wrap sm:items-center sm:justify-between">
        {items.map((item, i) => (
          <li key={i} className="flex items-center gap-2">
            <span className="size-1.5 shrink-0 rounded-full bg-saffron-400" aria-hidden="true" />
            <span>{item}</span>
          </li>
        ))}
      </ul>
    </div>
  );
}
