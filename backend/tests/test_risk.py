import risk

WATCHLIST = {
    "publishers": [{"name": "Shady Press", "aliases": ["Shady Publications"], "source": "test"}],
    "domains": ["shady.test"],
    "text_patterns": [{"pattern": r"guaranteed\s+publication", "reason": "Guarantees publication"}],
    "fake_metric_providers": ["Global Impact Factor"],
}


def v(**kw):
    base = {
        "name": "Good Journal", "publisher": "IEEE", "indexing": ["IEEE", "Scopus"], "verified": True,
        "url": "https://good.test", "url_kind": "official", "notes": "", "apc_inr": 0,
    }
    base.update(kw)
    return base


def test_green_for_verified_known_indexed():
    r = risk.assess(v(), WATCHLIST)
    assert r["level"] == "green"
    assert any("a publisher we recognise" in x for x in r["reasons"])
    assert "verify" in r["disclaimer"].lower()


def test_green_with_search_link_keeps_note():
    r = risk.assess(v(url_kind="search"), WATCHLIST)
    assert r["level"] == "green"
    assert any("past editions" in x for x in r["reasons"])


def test_yellow_when_unverified():
    r = risk.assess(v(verified=False), WATCHLIST)
    assert r["level"] == "yellow"
    assert any("not yet verified" in x for x in r["reasons"])


def test_yellow_unknown_publisher_no_indexing():
    r = risk.assess(v(publisher="Some Society", indexing=[], verified=False, apc_inr=None), WATCHLIST)
    assert r["level"] == "yellow"


def test_red_watchlist_publisher_alias():
    r = risk.assess(v(publisher="Shady Publications Ltd"), WATCHLIST)
    assert r["level"] == "red"
    assert any("watchlist" in x for x in r["reasons"])


def test_red_watchlist_domain_and_subdomain():
    assert risk.assess(v(url="https://conf.shady.test/cfp"), WATCHLIST)["level"] == "red"


def test_red_fast_acceptance():
    r = risk.assess(v(acceptance_days=3), WATCHLIST)
    assert r["level"] == "red"
    assert any("3 days" in x for x in r["reasons"])


def test_red_high_apc_without_indexing():
    r = risk.assess(v(publisher="Some Society", indexing=[], apc_inr=25000, verified=False), WATCHLIST)
    assert r["level"] == "red"
    assert any("no verified indexing" in x for x in r["reasons"])


def test_red_text_pattern_and_fake_metric():
    r = risk.assess(v(claims="Guaranteed publication! Global Impact Factor 5.2"), WATCHLIST)
    assert r["level"] == "red"
    assert len([x for x in r["reasons"] if "Guarantees" in x or "impact factor" in x]) == 2


def test_real_watchlist_patterns_fire():
    wl = risk.load_watchlist()
    assert risk.assess(v(claims="Acceptance within 48 hours"), wl)["level"] == "red"
    assert risk.assess(v(claims="100% acceptance"), wl)["level"] == "red"


def test_every_seed_venue_gets_reasons():
    import matcher
    wl = risk.load_watchlist()
    for venue in matcher.load_venues():
        r = risk.assess(venue, wl)
        assert r["level"] in {"green", "yellow", "red"}
        assert r["reasons"], venue["id"]
