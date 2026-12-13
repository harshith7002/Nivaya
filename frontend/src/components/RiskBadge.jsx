export const RISK = {
  green: { label: "Low risk signals", emoji: "🟢", cls: "bg-emerald-50 text-emerald-800 ring-emerald-200", dot: "bg-emerald-500" },
  yellow: { label: "Verify first", emoji: "🟡", cls: "bg-amber-50 text-amber-800 ring-amber-200", dot: "bg-amber-400" },
  red: { label: "Predatory signals", emoji: "🔴", cls: "bg-red-50 text-red-800 ring-red-200", dot: "bg-red-500" },
};

export default function RiskBadge({ level }) {
  const r = RISK[level] || RISK.yellow;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium ring-1 ${r.cls}`}>
      <span className={`h-2 w-2 rounded-full ${r.dot}`} />
      {r.label}
    </span>
  );
}
