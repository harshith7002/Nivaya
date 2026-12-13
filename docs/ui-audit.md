# Nivaya UI audit

Step 1 of the redesign: what makes the current UI read as "an AI-generated SaaS site", ranked by how much it hurts trust.

**How this was captured:** Playwright at 375×812 and 1280×900, local backend with seeded students, papers and outcome reports, `FAKE_LLM=1` for the finder. Screenshots are full-page JPEGs in [`ui-audit/before/`](ui-audit/before/). File names are `<page>-<width>.jpg`.

**Pages covered:**

| Page | Screenshots |
| --- | --- |
| `/` | `landing` |
| `/app` | `app-empty`, `app-loading`, `app-results`, `app-error` |
| `/explore` | `explore-filled`, `explore-empty` (a filter with no matches) |
| `/venues/ieee-access` | `venue` |
| `/u/asha_rao` | `profile` (visitor), `profile-owner` |
| unknown profile | `profile-missing` |
| `/settings` | `settings`, `settings-signed-out` |
| `/admin` | `admin`, `admin-signed-out` |
| other | `privacy`, `terms`, `404`, account menu (`menu`), report dialog (`dialog-report`), add-paper dialog (`dialog-add-paper`) |

**Already fine:**
- No horizontal overflow on any page at 375px.
- No console errors or warnings, apart from the expected 404 for an unknown profile.
- The copy has no stock buzzwords: zero hits for seamless, powerful, unlock, AI-powered, supercharge, leverage, or emoji/sparkles.

## Ranked issues

### 1. No typographic identity (high)

- One font stack, `ui-sans-serif, system-ui`. It renders as Segoe UI on Windows, Roboto on Android and SF on iPhone, so the brand looks different on every device and like every other Tailwind site on each.
- **No hierarchy except size and bold.**
  - 14px is 63% of all text on `/app` (171 of 266 text nodes) and 62% on `/`.
  - Headings, card titles, labels and buttons are all the same face at weight 500–600.
- **11 different font sizes are in use:** 10, 11, 12, 12.8, 14, 16, 18, 20, 24, 30 and 48px.
  - 10px and 11px appear in the feed avatars and leaderboard.
  - 12.8px comes from shadcn's `text-[0.8rem]` small button.
- **Four weights (400/500/600/700) without a rule.** Labels, chips, nav and buttons all sit at 500, so nothing stands out.
- See `landing-1280`, `app-results-1280`, `settings-375`.

### 2. Stock shadcn/Tailwind surface: "card soup" (high)

- Every surface is the same white `rounded-xl` box with a 1px slate border: venue results, feed, leaderboard, profile, settings sections, admin rows, the sign-in prompt and dialogs.
- Nothing distinguishes a *document* (a paper, a venue record) from a *control panel* (settings).
- **Five corner radii:** 8, 10, 14, 26px and full pills.
- **Shadows are the shadcn defaults or none.** The hero preview is the only place with depth.
- Background is pure `#fff` everywhere, with slate-50 bands as the only variation.
- See `explore-filled-1280`, `settings-1280`, `admin-1280`, `profile-1280`.

### 3. The core result, `/app`, is a grid of eight identical cards (high)

- **Every card looks the same.**
  - All eight have the same layout, badge position and "#N · Good fit" label. All say *Good fit*, so the label carries no information.
  - The useful part, *why* a venue is green, yellow or red, is collapsed behind "Why this badge?" on every non-red card.
- **"Published here? Report your result" appears 9 times** (eight cards plus a banner), which reads like a growth widget.
- **Too many colours on one screen:** the WhatsApp button adds a brand green next to the saffron CTA, the navy pills and the emerald/amber badges.
- **Keyword chips include filler words** like *system, predicts, random, forest, model, tested*. This is partly `FAKE_LLM`, so it needs re-checking with the real model before deciding whether to filter them.
- **The outline is plain:** small-caps headings with grey bullets. Placeholder text such as "Hypothesis 1" looks unfinished, though that's also `FAKE_LLM`.
- See `app-results-1280`, `app-results-375`.

### 4. Loading, empty and error states feel unfinished (high)

- **Finder loading** (`app-loading-375`): a spinner and the line "Waking up the server / analyzing… (can take up to a minute)".
  - The slash, the developer wording and the US "analyzing" next to the button's "Analysing…" all look rough.
  - There's no skeleton of the result layout, and the CTA fades to a pale saffron that looks broken.
- **Finder error** (`app-error-375`): a pink box saying "Our AI service is busy. Please try again in a minute."
  - It leads with "AI" and has no retry button.
  - It doesn't say that the free server may just be waking up.
- **Finder empty** (`app-empty-1280`): a large blank textarea and a disabled pale CTA. Nothing shows what you'll get, and there's no example to try.
- **Bare "Loading…" text** on Settings, Admin, the report dialog and the add-paper dialog. Only Explore and Profile have skeletons.
- **404** (`404-1280`): one centred line, "Page not found.", and a link, on an empty page.
- **Signed-out Settings and Admin** (`settings-signed-out-375`, `admin-signed-out-*`): a generic card with a button. They're correct but have no character.

### 5. Mobile tap targets below 44px (high on phones)

Share of interactive elements under 44px tall at 375px:

| Page | Under 44px |
| --- | --- |
| `/` | 16 of 21 |
| `/app` | 56 of 65 |
| `/explore` | 34 of 38 |
| `/venues/<id>` | 14 of 14 |
| `/settings` | 22 of 23 |

The worst cases:

| Element | Height |
| --- | --- |
| Inputs, comboboxes, filter selects, branch/budget/deadline pills | 32px (`h-8`) |
| Switches | 18px |
| Header nav and avatar | 32px |
| "Find venues" in the header | 36px |
| FAQ rows | 24px |
| "Why this badge?" summary | 20px |
| "Official site ↗" and "← Explore" links | 20px |
| Footer links | 16px |

The four filters on `/explore` are 32px-tall dropdowns two to a row, so they're cramped on a phone (`explore-filled-375`).

### 6. Landing structure is template-shaped (medium-high)

- **"How it works" is the exact generic pattern:** three equal cards with a number in a circle, then a dot legend (`landing-1280`).
- **Every section has the same rhythm:** centred `max-w-5xl` block, H2, grid. Nothing feels laid out for *this* content.
- **The hero has a soft gradient wash**, `from-accent-50/70` to white. It's mild but stock.
- **The red-flags section is the strongest content on the page**, and it sits below the fold after the generic steps.

### 7. Colour discipline (medium)

- **17 distinct text colours on `/`:** slate 400–900, navy 600/700/900, emerald, amber, red and sky.
- **Green means four different things:** "Low risk signals", "Realistic" selectivity, "Accepted" and "Verified author" all use the same emerald. Students can't tell a *risk* verdict from an *outcome* from a *verification*.
- **Selectivity chips** (Reach amber, Realistic emerald, Safe sky) clash with the risk colours. Amber means both "Verify first" and "Reach".
- **Brand colours from outside** add more: LinkedIn blue, WhatsApp green and the Google logo.

### 8. Inconsistent controls (medium)

- **Three kinds of toggle:** native checkboxes on `/app` ("Show realistic options first") and `/admin` ("Show hidden"), shadcn Switches on `/settings`, and custom pill buttons for branch, budget and deadline.
- **Admin "Hide" buttons** are red pills on every row, so they shout louder than the content.
- **The outline actions** ("Copy Markdown", "Download .md") are outline buttons, while "Copy summary" sits next to a solid WhatsApp button.

### 9. Copy (medium)

- **The copy is mostly concrete and honest already.** The problems are tone and context, not buzzwords:
  - "No predatory traps, no guesswork." and "in 2 minutes" read like slogans.
  - Error copy leads with "Our AI service" (`backend/app.py`).
  - US and Indian spellings are mixed: *analyzing* vs *Analysing*.
- **No Indian-student specifics** anywhere: placements, M.Tech/PhD Scopus requirements, UGC-CARE, NAAC/NBA, or "your guide asked for an IEEE paper". The eyebrow "For B.Tech and M.Tech students in India" is the only local note.
- **"Find venues" is the label for three different buttons** (header, hero, form submit) with different meanings.

### 10. Dialogs on phones (medium)

- **The report dialog at 375** (`dialog-report-375`) is a long form inside a centred modal.
  - It has an internal scrollbar, and the submit button sits below the fold with no sticky footer.
  - The radio labels for "Accepted / Rejected / Withdrawn" are small and close together.
- **The add-paper dialog** (`dialog-add-paper-375`) has the same structure, but it's shorter.

### 11. Contrast details (low-medium, to confirm with Lighthouse)

- **Slate-400 (about 2.6:1 on white)** is used for the FAQ "+" glyph and the external-link icons in the feed and paper lists. It's decorative, but the "+" is the only open/close cue.
- **The disabled CTA** (pale saffron with grey text) is hard to read and looks broken rather than "not ready yet".
- An automated contrast pass couldn't parse `oklch()` colours, so most of its hits were false. Step 4's Lighthouse run is the authority here.

### 12. Performance baseline notes (low now, matters for Step 3)

- **One 447 KB JS bundle** (144 KB gzip) serves every page, including the landing page. There's no route-level code splitting.
- **Fonts cost nothing today** because they're system fonts. The new direction adds at most 2 self-hosted, subset families (Latin plus ₹) with `font-display: swap`, preloading only the heading weight.
- **The 82 KB CSS** includes all shadcn styles.

## What Step 2 should fix first

1. Type: a real display face plus one text face, a 6-step scale and a weight rule.
2. A result card that leads with the *reasons*, with distinct visual languages for risk, outcome and verification.
3. Loading, empty and error states written by a person, with skeletons that match the final layout.
4. 44px targets on phones.
5. Replacing the 3-step cards with a real annotated result.

## Step 2: two directions

Both mocks use the same draft copy, the same real numbers and the same sample venue (IEEE INDICON). The only difference is the design. They're dev-only pages at `/_mock/a` and `/_mock/b`, and production builds don't include them. Screenshots are in [`ui-audit/directions/`](ui-audit/directions/).

| | A: Academic editorial | B: Precise tool |
| --- | --- | --- |
| 1280 | ![A at 1280](ui-audit/directions/a-1280.png) | ![B at 1280](ui-audit/directions/b-1280.png) |
| 375 | ![A at 375](ui-audit/directions/a-375.png) | ![B at 375](ui-audit/directions/b-375.png) |

### A: Academic editorial

- **Type:** Source Serif 4 for headings, venue names and numbers; Instrument Sans for body text.
  - Labels are small caps with letter-spacing, like a journal's section heads.
- **Colour:** paper off-white background (`#faf7f0`), ink navy text, saffron only for the main button and the footnote numbers.
- **The result card is a catalogue record.**
  - A heavy rule on top, a dotted-rule definition list (Indexed in / Fees / Deadline / Students say), and the reasons as numbered footnotes under "Why we say low risk".
  - It ends with a citation-style italic line: checked date, source, "signals, not a verdict".
- **Feel:** a university library or a good journal website. Calm and trustworthy, and it reads well for long text such as reasons, outlines and the privacy page.
- **Fonts:** about 81 KB, Latin only (Source Serif 4 weight axis 51 KB plus Instrument Sans 30 KB).
- **Risk:** it's less dense, so results take more scrolling, and editorial styling can feel slow if it's overdone in the tool screens.

### B: Precise tool

- **Type:** IBM Plex Sans for text; IBM Plex Mono for every piece of data (indexing, fit score, report numbers, signals, dates).
- **Colour:** high-contrast navy on white, square 3–4px corners, 1px rules, amber for the main button.
- **The hero *is* the form.** The abstract box, with its settings summary in mono, is the call to action, so the landing page and `/app` merge.
- **The result card is a dense data row.**
  - A grey header with `#01 · FIT 68/100` and `RISK: LOW`.
  - Label/value rows, then signals as a checklist with ✓, ! and ✕ markers explained by a small legend.
- **Feel:** a Bloomberg-lite instrument. Fast to scan and compare eight results, and it suits Explore, admin and stats tables.
- **Fonts:** about 100 KB as mocked (Plex Sans 400/500/600 plus Mono 400/500). That drops to about 61 KB if we keep Sans 400/600 and Mono 400.
- **Risk:** it can read as "developer tool" to a first-year student, and mono paragraphs (the signals) are slower to read than prose.

### Shared by both, whichever you pick

- Navy and amber/saffron brand colours and the custom N mark.
- Two self-hosted font families with `font-display: swap`.
- 44px or taller tap targets (both mocks pass at 375; the only small link is the logo).
- The reasons shown open on the card, never collapsed.
- A human-voice headline: *"Publish your project somewhere that actually counts."*
