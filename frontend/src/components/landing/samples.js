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
  notes: "",
  selectivity: "realistic",
  match_score: 68,
  matched_keywords: ["machine learning", "smart grid"],
  fit_notes: [],
  risk: {
    level: "green",
    reasons: [
      "Published by IEEE, a publisher we recognise.",
      "Indexed in IEEE Xplore and Scopus.",
      "Our link shows past editions. Find this year's call for papers before submitting.",
    ],
  },
};
