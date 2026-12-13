// Static sample data for the landing page. Same shape as /api/analyze venues, so the real VenueCard renders it.

// A real venue from our list (data/venues.json), as the finder would show it.
export const SAMPLE_GOOD = {
  id: "ieee-indicon",
  name: "IEEE India Council International Conference (INDICON)",
  type: "conference",
  publisher: "IEEE",
  indexing: ["IEEE", "Scopus"],
  deadline: "Check site",
  fees: "Registration fee (check site)",
  url: "https://ieeexplore.ieee.org/search/searchresult.jsp?queryText=INDICON",
  url_kind: "search",
  notes: "Flagship IEEE event. Confirm the current edition's IEEE sponsorship on its official site.",
  selectivity: "realistic",
  match_score: 68,
  matched_keywords: ["machine learning", "smart grid"],
  fit_notes: [],
  risk: {
    level: "green",
    reasons: ["Known publisher: IEEE", "Indexing on record: IEEE, Scopus"],
  },
};

// Made up on purpose (not a real journal): the reasons are the ones our rules produce (backend/risk.py).
export const SAMPLE_BAD = {
  id: "example-predatory",
  name: "International Journal of Rapid Engineering Research",
  type: "journal",
  publisher: "Unknown publisher",
  indexing: [],
  deadline: "Rolling: “decision in 3 days”",
  fees: "~₹8,500 APC, pay after acceptance",
  url: null,
  notes: "",
  selectivity: "safe",
  match_score: 74,
  matched_keywords: ["machine learning", "smart grid"],
  fit_notes: [],
  risk: {
    level: "red",
    reasons: [
      "Promises a decision within 3 days; real peer review takes weeks",
      "Advertises a metric from 'International Impact Index', which is not a recognised impact factor",
      "High fee (about ₹8,500) with no verified indexing",
      "Publisher 'Unknown publisher' is not on our known-publisher list",
    ],
  },
};
