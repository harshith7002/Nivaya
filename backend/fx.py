"""Approximate currency conversion for fees and the budget filter. Rates live in data/fx.json."""
import json

import config

CURRENCIES = ("USD", "INR", "EUR", "GBP", "IDR", "NGN", "BDT", "LKR", "NPR")


def load_rates(path=None):
    path = path or (config.DATA_DIR / "fx.json")
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    rates = {k: float(v) for k, v in data["rates"].items() if k in CURRENCIES}
    missing = set(CURRENCIES) - set(rates)
    if missing:
        raise ValueError(f"fx.json is missing rates for {sorted(missing)}")
    return {"as_of": data["as_of"], "base": "USD", "rates": rates}


def to_usd(amount, currency, rates):
    """Convert an amount in `currency` to USD. None stays None."""
    if amount is None:
        return None
    return float(amount) / rates[currency]


def venue_fee_usd(venue, rates):
    """The venue's open-access/registration fee in USD: apc_usd if stored, else converted from apc_inr."""
    usd = venue.get("apc_usd")
    if isinstance(usd, (int, float)):
        return float(usd)
    inr = venue.get("apc_inr")
    if isinstance(inr, (int, float)):
        return to_usd(inr, "INR", rates)
    return None
