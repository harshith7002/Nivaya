import pytest

import app as app_module
import llm

IDEA = ("A deep learning system that segments brain tumours in MRI scans using a lightweight U-Net, "
        "designed to run on low-cost hospital hardware in rural India.")


@pytest.fixture
def client(monkeypatch, tmp_path):
    monkeypatch.setattr(app_module.config, "DB_PATH", str(tmp_path / "t.db"))
    monkeypatch.setattr(llm, "extract_keywords", lambda idea, field: {
        "domain": "computer vision", "subdomains": ["medical imaging"],
        "keywords": ["deep learning", "image segmentation", "medical imaging", "mri", "u-net",
                     "convolutional neural networks", "edge computing", "healthcare"],
    })
    monkeypatch.setattr(llm, "generate_outline", lambda idea, field, ex: llm._fake_outline(idea))
    return app_module.create_app(rate_limit=3).test_client()


def body(**kw):
    b = {"idea": IDEA, "field": "CS", "budget": "any", "timeline_months": 3}
    b.update(kw)
    return b


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200 and r.json["status"] == "ok"
    idx = r.json["indexed"]
    assert set(idx) == {"Scopus", "WoS"} and 0 < idx["WoS"] <= idx["Scopus"] <= r.json["venues"]


def test_health_counts_only_verified_indexing(client):
    # Reuse the fixture's environment (tmp DB, fake LLM), but with a tiny venue list.
    venues = [
        {"id": "a", "verified": True, "indexing": ["Scopus", "WoS"]},
        {"id": "b", "verified": True, "indexing": ["Scopus"]},
        {"id": "c", "verified": False, "indexing": ["Scopus", "WoS"]},
        {"id": "d", "indexing": ["Scopus"]},
    ]
    d = app_module.create_app(venues=venues).test_client().get("/api/health").json
    assert d["venues"] == 4
    assert d["indexed"] == {"Scopus": 2, "WoS": 1}


def test_analyze_shape(client):
    r = client.post("/api/analyze", json=body())
    assert r.status_code == 200
    d = r.json
    assert {"keywords", "domain", "venues", "outline", "outline_markdown"} <= set(d)
    assert 5 <= len(d["venues"]) <= 8
    v = d["venues"][0]
    assert v["risk"]["level"] in {"green", "yellow", "red"} and v["risk"]["reasons"]
    assert v["selectivity"] in {"reach", "realistic", "safe"}
    assert len(d["outline"]["scholar_queries"]) == 5


@pytest.mark.parametrize("bad", [
    {"idea": "too short"}, {"field": "Biology"}, {"budget": "10k"}, {"timeline_months": 2},
])
def test_validation(client, bad):
    r = client.post("/api/analyze", json=body(**bad))
    assert r.status_code == 400 and "fields" in r.json


def test_rate_limit(client):
    for _ in range(3):
        client.post("/api/analyze", json=body(idea="x"))
    r = client.post("/api/analyze", json=body())
    assert r.status_code == 429


def test_waitlist(client):
    assert client.post("/api/waitlist", json={"email": "bad"}).status_code == 400
    r1 = client.post("/api/waitlist", json={"email": "Student@Example.com"})
    r2 = client.post("/api/waitlist", json={"email": "student@example.com"})
    assert r1.json == {"ok": True, "already": False}
    assert r2.json["already"] is True


def test_key_rotation_falls_back_on_429():
    calls = []

    class Resp:
        def __init__(self, code, content=None):
            self.status_code = code
            self._content = content

        def json(self):
            return {"choices": [{"message": {"content": self._content}}]}

    def fake_post(url, headers, json, timeout):
        key = headers["Authorization"].split()[-1]
        calls.append(key)
        return Resp(429) if key == "k1" else Resp(200, '{"ok": true}')

    rot = llm.KeyRotator(["k1", "k2"])
    assert llm.chat_json("s", "u", rotator=rot, post=fake_post) == {"ok": True}
    assert calls == ["k1", "k2"]

    rot_all_bad = llm.KeyRotator(["k1"])
    with pytest.raises(llm.LLMError):
        llm.chat_json("s", "u", rotator=rot_all_bad, post=fake_post)


def test_reasoning_effort_and_ignores_reasoning_field(caplog):
    seen = {}

    class Resp:
        status_code = 200

        def json(self):
            return {"choices": [{"message": {"content": '{"ok": true}', "reasoning": "thinking..."}}]}

    def fake_post(url, headers, json, timeout):
        seen.update(json)
        return Resp()

    rot = llm.KeyRotator(["k1"])
    with caplog.at_level("INFO", logger="nivaya.llm"):
        assert llm.chat_json("s", "u", max_completion_tokens=800, model="openai/gpt-oss-20b", rotator=rot, post=fake_post) == {"ok": True}
    assert seen["reasoning_effort"] == "low"
    assert seen["max_completion_tokens"] == 800
    assert seen["model"] == "openai/gpt-oss-20b"
    assert "max_tokens" not in seen
    assert "succeeded in" in caplog.text


def test_404_logs_model_not_found(caplog):
    class Resp:
        status_code = 404

    def fake_post(url, headers, json, timeout):
        return Resp()

    rot = llm.KeyRotator(["k1"])
    with caplog.at_level("ERROR", logger="nivaya.llm"):
        with pytest.raises(llm.LLMError, match="model not found"):
            llm.chat_json("s", "u", rotator=rot, post=fake_post)
    assert "model not found" in caplog.text.lower()
