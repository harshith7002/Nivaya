// Shared copy and data for the two design-direction mocks (dev-only, /_mock/a and /_mock/b).
// Same words and the same venue in both, so the comparison is about design, not content.
// Numbers are real: backend/data/venues.json has 118 venues, 81 Scopus-indexed, 47 in Web of Science.

export const STATS = { venues: 118, scopus: 81, wos: 47, ieee: 41, elsevier: 33, springer: 29, checked: "2 Dec 2026" };

export const COPY = {
  eyebrow: "For B.Tech and M.Tech students in India",
  headline: "Publish your project somewhere that actually counts.",
  sub:
    "Your college wants an indexed paper before placements, and your inbox is full of journals promising acceptance in 3 days. Paste your abstract and we'll match it to real IEEE, Springer and Elsevier venues, with the warning signs spelled out, so you don't pay ₹8,000 to a journal nobody indexes.",
  cta: "Check my abstract",
  secondary: "See a sample result",
  note: "Free while in early access. Sign in only if you want to save results.",
};

export const VENUE = {
  name: "IEEE India Council International Conference",
  short: "INDICON",
  kind: "Conference",
  publisher: "IEEE",
  indexing: ["IEEE Xplore", "Scopus"],
  fees: "Registration fee, check this year's site",
  deadline: "Not confirmed yet, check site",
  fit: 68,
  matched: ["smart grid", "machine learning"],
  risk: "low",
  reasons: [
    { ok: true, text: "Published by IEEE, a publisher we recognise." },
    { ok: true, text: "Proceedings are listed in IEEE Xplore and Scopus." },
    { ok: null, text: "Our link shows past editions. Find this year's call for papers before submitting." },
  ],
  stats: { reports: 14, accepted: 0.64, reviewWeeks: 9, fee: 9500 },
  source: "ieeexplore.ieee.org",
};
