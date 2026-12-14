import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { getFx } from "@/api.js";

// Fallback rates (units per 1 USD), replaced by /api/fx once it loads. Keep roughly in step with backend/data/fx.json.
const FALLBACK = { USD: 1, INR: 92.55, EUR: 0.927, GBP: 0.774, IDR: 18413, NGN: 1377.4, BDT: 124.87, LKR: 333.11, NPR: 148.09 };

export const CURRENCIES = [
  ["USD", "US dollar"],
  ["INR", "Indian rupee"],
  ["EUR", "Euro"],
  ["GBP", "British pound"],
  ["IDR", "Indonesian rupiah"],
  ["NGN", "Nigerian naira"],
  ["BDT", "Bangladeshi taka"],
  ["LKR", "Sri Lankan rupee"],
  ["NPR", "Nepalese rupee"],
];
const CODES = CURRENCIES.map(([c]) => c);
const KEY = "nivaya.currency";

// "Low budget" ceiling in each currency: round numbers near ₹5,000 (the original filter).
export const LOW_BUDGET = { USD: 60, INR: 5000, EUR: 55, GBP: 45, IDR: 1000000, NGN: 80000, BDT: 7000, LKR: 18000, NPR: 8000 };

/** USD by default; INR when the browser's locale is en-IN; a saved choice wins. */
export function defaultCurrency() {
  try {
    const saved = localStorage.getItem(KEY);
    if (CODES.includes(saved)) return saved;
  } catch {
    /* storage blocked */
  }
  const langs = typeof navigator !== "undefined" ? navigator.languages || [navigator.language] : [];
  return langs.some((l) => /^en-IN$/i.test(l || "")) ? "INR" : "USD";
}

const locale = (c) => (c === "INR" ? "en-IN" : "en");

export function formatMoney(amount, currency, exact = false) {
  if (amount == null) return "";
  if (exact) {
    return new Intl.NumberFormat(locale(currency), { style: "currency", currency, maximumFractionDigits: 0 }).format(amount);
  }
  // Round converted amounts so they don't look more precise than they are.
  const digits = Math.abs(amount) >= 1000 ? -Math.floor(Math.log10(Math.abs(amount))) + 2 : 0;
  const factor = 10 ** -Math.min(0, digits);
  const rounded = digits < 0 ? Math.round(amount / factor) * factor : Math.round(amount);
  return new Intl.NumberFormat(locale(currency), { style: "currency", currency, maximumFractionDigits: 0 }).format(rounded);
}

const CurrencyContext = createContext(null);

export function CurrencyProvider({ children }) {
  const [currency, setCurrencyState] = useState(defaultCurrency);
  const [fx, setFx] = useState({ rates: FALLBACK, as_of: null });

  useEffect(() => {
    getFx().then((d) => d?.rates && setFx({ rates: { ...FALLBACK, ...d.rates }, as_of: d.as_of }), () => {});
  }, []);

  const value = useMemo(() => {
    const convert = (amount, from, to = currency) =>
      amount == null ? null : (amount / (fx.rates[from] || 1)) * (fx.rates[to] || 1);
    return {
      currency,
      setCurrency(c) {
        if (!CODES.includes(c)) return;
        setCurrencyState(c);
        try {
          localStorage.setItem(KEY, c);
        } catch {
          /* storage blocked */
        }
      },
      rates: fx.rates,
      asOf: fx.as_of,
      convert,
      /** Format an amount given in `from` currency in the reader's currency. */
      money: (amount, from = "USD") =>
        from === currency ? formatMoney(amount, currency, true) : formatMoney(convert(amount, from), currency),
    };
  }, [currency, fx]);

  return <CurrencyContext.Provider value={value}>{children}</CurrencyContext.Provider>;
}

export function useCurrency() {
  const ctx = useContext(CurrencyContext);
  if (!ctx) throw new Error("useCurrency needs <CurrencyProvider>");
  return ctx;
}

/** Compact currency picker. */
export function CurrencySelect({ id = "currency", className = "", label = "Currency" }) {
  const { currency, setCurrency } = useCurrency();
  return (
    <label htmlFor={id} className={`inline-flex items-center gap-2 text-sm text-ink-2 ${className}`}>
      <span>{label}</span>
      <select
        id={id}
        value={currency}
        onChange={(e) => setCurrency(e.target.value)}
        className="data h-11 rounded-md border border-rule-strong bg-surface px-2 text-sm text-ink focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ink sm:h-9"
      >
        {CURRENCIES.map(([code, name]) => (
          <option key={code} value={code}>
            {code} · {name}
          </option>
        ))}
      </select>
    </label>
  );
}
