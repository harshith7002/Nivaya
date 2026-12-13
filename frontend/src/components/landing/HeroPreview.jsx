import { useEffect, useRef } from "react";
import VenueCard from "@/components/VenueCard.jsx";
import { SAMPLE_BAD, SAMPLE_GOOD } from "./samples.js";

/** Hero preview: a real VenueCard (green) in front of a red "predatory" example, both static sample data. */
export default function HeroPreview() {
  const back = useRef(null);
  // The red card is decoration here (the full example is in the red-flags section): keep it out of
  // tab order and screen readers. React 18 has no `inert` prop, so set the attribute directly.
  useEffect(() => back.current?.setAttribute("inert", ""), []);

  return (
    <figure className="relative mx-auto w-full max-w-md pt-14 lg:mx-0 lg:mt-2">
      <div
        ref={back}
        aria-hidden="true"
        className="pointer-events-none absolute inset-x-3 top-0 bottom-20 origin-bottom-left rotate-[4deg] overflow-hidden rounded-xl opacity-95 select-none sm:inset-x-6"
      >
        <VenueCard v={SAMPLE_BAD} sample className="h-full border-red-200 shadow-md" />
      </div>
      <div className="relative -rotate-1">
        <VenueCard v={SAMPLE_GOOD} rank={1} sample className="shadow-xl shadow-accent-900/10" />
      </div>
      <figcaption className="mt-4 text-center text-xs text-slate-500">
        Sample results. The red card is a made-up example of a predatory journal.
      </figcaption>
    </figure>
  );
}
