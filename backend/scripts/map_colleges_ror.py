"""One-off: map data/colleges.json names to ROR organisations, strictly.

For each old dropdown name, searches ROR and accepts a candidate only when one of the name's variants
(the name itself, the part before or inside brackets, and IIT/NIT/IIIT abbreviations spelled out) equals
one of the candidate's names, aliases, labels or acronyms after normalising case and punctuation, and the
candidate is in India. Unmatched names stay null so nothing is mislabelled. The result was reviewed by hand.
Run: python scripts/map_colleges_ror.py
"""
import json
import re
import time
from pathlib import Path

import requests

DATA = Path(__file__).resolve().parent.parent / "data"
ABBR = [(r"^IIT \(BHU\) ", "Indian Institute of Technology BHU "), (r"^IIT \(ISM\) ", "Indian Institute of Technology (Indian School of Mines) "),
        (r"^IITDM ", "Indian Institute of Information Technology Design and Manufacturing "),
        (r"^IIITDM ", "Indian Institute of Information Technology, Design and Manufacturing "),
        (r"^IIIT ", "Indian Institute of Information Technology "), (r"^IIT ", "Indian Institute of Technology "),
        (r"^NIT ", "National Institute of Technology ")]


def norm(s):
    s = s.lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def variants(name):
    out = {name}
    m = re.match(r"^(.*?)\s*\((.*?)\)\s*(.*)$", name)
    if m:
        out |= {m.group(1) + (" " + m.group(3) if m.group(3) else ""), m.group(2), (m.group(1) + " " + m.group(3)).strip()}
    for v in list(out):
        for pat, rep in ABBR:
            if re.match(pat, v):
                out.add(re.sub(pat, rep, v))
    return {norm(v) for v in out if v and len(v) > 2}


def org_names(org):
    return {norm(n["value"]) for n in org["names"]}


def search(q):
    for _ in range(3):
        try:
            r = requests.get("https://api.ror.org/v2/organizations", params={"query": q}, timeout=30)
            r.raise_for_status()
            return r.json().get("items", [])[:10]
        except requests.RequestException:
            time.sleep(2)
    return []


names = json.loads((DATA / "colleges.json").read_text(encoding="utf-8"))["colleges"]
out = {}
for name in names:
    want = variants(name)
    pick = None
    for q in sorted(want, key=len, reverse=True)[:3]:
        for org in search(q):
            loc = (org.get("locations") or [{}])[0].get("geonames_details", {})
            if loc.get("country_code") == "IN" and org.get("status") == "active" and want & org_names(org):
                display = next(n["value"] for n in org["names"] if "ror_display" in n["types"])
                pick = {"ror_id": org["id"].rsplit("/", 1)[-1], "name": display, "country_code": "IN"}
                break
        if pick:
            break
        time.sleep(0.2)
    out[name] = pick
    print(("OK  " if pick else "--  ") + name + (f"  ->  {pick['name']} ({pick['ror_id']})" if pick else ""))
(DATA / "college_ror.json").write_text(json.dumps({
    "_readme": "Old college dropdown names mapped to ROR (ror.org) organisations by scripts/map_colleges_ror.py, "
               "reviewed by hand. null = no exact match; those rows keep their name and get no ROR id.",
    "colleges": out}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8", newline="\n")
print(sum(1 for v in out.values() if v), "of", len(out), "matched")
