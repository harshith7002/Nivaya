import { useId } from "react";

// Square markers (not round dots) so risk never looks like the green "verified" seal or an outcome colour.
export const RISK = {
  green: {
    label: "Low risk",
    emoji: "🟢",
    text: "text-ok",
    mark: "bg-ok",
    help: "Known publisher and indexing we could confirm. Still check this year's fees and deadline.",
  },
  yellow: {
    label: "Check first",
    emoji: "🟡",
    text: "text-warn",
    mark: "bg-saffron",
    help: "Nothing alarming, but something we couldn't confirm. Read the reasons before you submit.",
  },
  red: {
    label: "Predatory signals",
    emoji: "🔴",
    text: "text-bad",
    mark: "bg-bad",
    help: "Several warning signs that match predatory journals. We'd avoid paying this one.",
  },
};

/** Risk label with a tooltip explaining what the level means. Focusable, so keyboard users get it too. */
export default function RiskBadge({ level }) {
  const r = RISK[level] || RISK.yellow;
  const id = useId();
  return (
    <span className="group/risk relative inline-flex">
      <span
        tabIndex={0}
        aria-describedby={id}
        className={`inline-flex min-h-11 cursor-help items-center gap-1.5 rounded-sm text-sm font-semibold sm:min-h-6 ${r.text}`}
      >
        <span className={`size-2.5 ${r.mark}`} aria-hidden="true" />
        {r.label}
      </span>
      <span
        id={id}
        role="tooltip"
        className="pointer-events-none invisible absolute top-full right-0 z-20 mt-2 w-64 rounded-md bg-ink px-3 py-2 text-xs font-normal leading-snug text-paper opacity-0 shadow-overlay transition-opacity group-focus-within/risk:visible group-focus-within/risk:opacity-100 group-hover/risk:visible group-hover/risk:opacity-100"
      >
        {r.help}
      </span>
    </span>
  );
}
