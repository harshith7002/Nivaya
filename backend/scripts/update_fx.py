"""Refresh backend/data/fx.json from open.er-api.com (free, no key). Run now and then; rates are approximate."""
import datetime
import json
import sys
from pathlib import Path

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import fx  # noqa: E402

path = Path(__file__).resolve().parent.parent / "data" / "fx.json"
resp = requests.get("https://open.er-api.com/v6/latest/USD", timeout=20)
resp.raise_for_status()
live = resp.json()["rates"]
data = json.loads(path.read_text(encoding="utf-8"))
data["as_of"] = datetime.date.today().isoformat()
data["rates"] = {c: (round(live[c], 3) if live[c] < 10 else round(live[c], 2)) for c in fx.CURRENCIES}
path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
print("Updated", path, data["as_of"], data["rates"])
