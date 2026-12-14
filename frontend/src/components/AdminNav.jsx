import { Link } from "react-router-dom";

/** Tabs between the admin pages. */
export default function AdminNav({ current }) {
  const tabs = [
    ["reports", "/admin", "Reports"],
    ["stats", "/admin/stats", "Stats"],
  ];
  return (
    <nav aria-label="Admin" className="mb-6 flex gap-1 border-b border-rule">
      {tabs.map(([key, to, label]) => (
        <Link
          key={key}
          to={to}
          aria-current={current === key ? "page" : undefined}
          className={`-mb-px flex min-h-11 items-center border-b-2 px-3 text-sm font-medium sm:min-h-9 ${
            current === key ? "border-ink text-ink" : "border-transparent text-ink-3 hover:text-ink"
          }`}
        >
          {label}
        </Link>
      ))}
    </nav>
  );
}
