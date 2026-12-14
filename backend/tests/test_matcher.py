from datetime import date

import matcher


def venue(id, topics, type="conference", fields=("CS",), fee_model="registration", apc_inr=None, months=()):
    return {
        "id": id, "name": id.upper(), "type": type, "publisher": "IEEE", "indexing": ["IEEE"],
        "topics": list(topics), "fields": list(fields), "url": "https://x.test", "fee_model": fee_model,
        "apc_inr": apc_inr, "typical_deadline_months": list(months), "verified": True,
    }


EXTRACTION = {
    "domain": "computer vision",
    "subdomains": ["medical imaging"],
    "keywords": ["deep learning", "image segmentation", "convolutional neural networks", "medical images"],
}


def ids(results):
    return [r["venue"]["id"] for r in results]


def test_tokens_stem_and_drop_stopwords():
    assert matcher.tokens("Networks using Images") == ["network", "image"]


def test_relevant_venue_ranks_above_unrelated():
    vs = [
        venue("vision", ["computer vision", "deep learning", "medical imaging", "image processing"]),
        venue("power", ["power systems", "smart grid"]),
        venue("partial", ["neural networks"]),
    ]
    res = matcher.match_venues(EXTRACTION, "CS", "any", 6, venues=vs)
    assert ids(res)[0] == "vision"
    assert "power" not in ids(res)
    assert "deep learning" in res[0]["matched_keywords"]
    assert 0 < res[0]["match_score"] <= 100


def test_field_filter_and_aliases():
    vs = [venue("ece-only", ["computer vision"], fields=["ECE"]), venue("all", ["computer vision"], fields=["All"])]
    assert ids(matcher.match_venues(EXTRACTION, "CS", "any", 6, venues=vs)) == ["all"]
    assert set(ids(matcher.match_venues(EXTRACTION, "EEE", "any", 6, venues=vs))) == {"ece-only", "all"}
    assert len(matcher.match_venues(EXTRACTION, "Other", "any", 6, venues=vs)) == 2


def test_budget_filters_known_fees():
    vs = [
        venue("free-j", ["computer vision"], type="journal", fee_model="free", apc_inr=0),
        venue("apc-j", ["computer vision"], type="journal", fee_model="apc", apc_inr=170000),
        venue("apc-unknown", ["computer vision"], type="journal", fee_model="apc"),
        venue("conf", ["computer vision"]),
    ]
    free = ids(matcher.match_venues(EXTRACTION, "CS", "free", 6, venues=vs))
    assert "apc-j" not in free and "apc-unknown" not in free
    assert "free-j" in free and "conf" in free
    assert "apc-j" in ids(matcher.match_venues(EXTRACTION, "CS", "any", 6, venues=vs))


def test_short_timeline_penalises_journals():
    vs = [
        venue("journal", ["computer vision", "deep learning"], type="journal", fee_model="free", apc_inr=0),
        venue("conf", ["computer vision", "deep learning"]),
    ]
    res = matcher.match_venues(EXTRACTION, "CS", "any", 1, venues=vs)
    assert ids(res)[0] == "conf"
    journal = next(r for r in res if r["venue"]["id"] == "journal")
    assert any("Journal reviews" in n for n in journal["fit_notes"])


def test_deadline_month_window():
    today = date(2026, 12, 13)
    vs = [venue("soon", ["computer vision"], months=[1]), venue("later", ["computer vision"], months=[8])]
    res = matcher.match_venues(EXTRACTION, "CS", "any", 1, venues=vs, today=today)
    assert ids(res)[0] == "soon"


def test_deadline_label_never_invents_dates():
    assert matcher.deadline_label({"typical_deadline_months": []}) == "Check site"
    assert matcher.deadline_label({"type": "journal", "typical_deadline_months": []}) == "Rolling submissions"
    assert "Mar" in matcher.deadline_label({"typical_deadline_months": [3]})


def test_real_dataset_loads_and_matches():
    vs = matcher.load_venues()
    assert 150 <= len(vs) <= 200
    for v in vs:
        assert v["typical_deadline_months"] == [] or all(1 <= m <= 12 for m in v["typical_deadline_months"])
        assert v.get("selectivity") in {"reach", "realistic", "safe"}
    res = matcher.match_venues(EXTRACTION, "CS", "any", 6, venues=vs)
    assert 5 <= len(res) <= 8
