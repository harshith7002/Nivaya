"""Groq LLM calls: keyword extraction and paper outline.

The LLM is never asked for venues. Only two calls exist:
  extract_keywords(idea, field) -> {domain, subdomains, keywords}
  generate_outline(idea, field, extraction) -> outline dict
"""
import itertools
import json
import logging
import threading
import time

import requests

import config

log = logging.getLogger("nivaya.llm")

GROQ_URL = "https://api.groq.com/openai/v1/chat/completions"
RETRYABLE = {429, 500, 502, 503, 504}


class LLMError(Exception):
    pass


class KeyRotator:
    """Round-robin over API keys; a failing key hands the request to the next one."""

    def __init__(self, keys):
        self.keys = list(keys)
        self._cycle = itertools.cycle(range(len(self.keys))) if self.keys else None
        self._lock = threading.Lock()

    def order(self):
        """All keys, starting from the next one in rotation."""
        if not self.keys:
            return []
        with self._lock:
            start = next(self._cycle)
        return self.keys[start:] + self.keys[:start]


_rotator = None


def _get_rotator():
    global _rotator
    if _rotator is None:
        _rotator = KeyRotator(config.groq_keys())
    return _rotator


def chat_json(
    system,
    user,
    temperature=0.2,
    max_completion_tokens=1500,
    model=None,
    rotator=None,
    post=requests.post,
):
    """Call Groq in JSON mode, trying each key until one succeeds."""
    rotator = rotator or _get_rotator()
    keys = rotator.order()
    if not keys:
        raise LLMError("No GROQ_API_KEYS configured")

    model = model or config.GROQ_OUTLINE_MODEL
    payload = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "temperature": temperature,
        "max_completion_tokens": max_completion_tokens,
        "response_format": {"type": "json_object"},
        "reasoning_effort": "low",
    }
    last_error = None
    for key in keys:
        t0 = time.monotonic()
        try:
            resp = post(
                GROQ_URL,
                headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
                json=payload,
                timeout=45,
            )
        except requests.RequestException as exc:
            last_error = f"network error: {exc.__class__.__name__}"
            log.warning("Groq %s network error after %.2fs: %s", model, time.monotonic() - t0, exc.__class__.__name__)
            continue
        elapsed = time.monotonic() - t0
        if resp.status_code in RETRYABLE or resp.status_code == 401:
            last_error = f"HTTP {resp.status_code}"
            log.warning("Groq %s returned HTTP %s in %.2fs", model, resp.status_code, elapsed)
            continue
        if resp.status_code == 404:
            log.error("Groq model not found (HTTP 404) in %.2fs: %s", elapsed, model)
            raise LLMError(f"Groq model not found (HTTP 404): {model}")
        if resp.status_code != 200:
            log.warning("Groq %s returned HTTP %s in %.2fs", model, resp.status_code, elapsed)
            raise LLMError(f"Groq returned HTTP {resp.status_code}")
        log.info("Groq %s succeeded in %.2fs", model, elapsed)
        try:
            # Reasoning models may include a `reasoning` field on message; only parse `content`.
            content = resp.json()["choices"][0]["message"]["content"]
            return json.loads(content)
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            raise LLMError("Groq returned malformed JSON") from exc
    raise LLMError(f"All Groq keys failed ({last_error})")


# ---------- validation helpers ----------

def _str_list(value, min_len=0, max_len=50, item_max=200):
    if not isinstance(value, list):
        return []
    out = []
    for v in value:
        if isinstance(v, str) and v.strip():
            out.append(v.strip()[:item_max])
    return out[:max_len] if len(out) >= min_len else []


def validate_extraction(data):
    if not isinstance(data, dict):
        raise LLMError("Extraction is not an object")
    domain = data.get("domain")
    keywords = _str_list(data.get("keywords"), max_len=12, item_max=60)
    keywords = list(dict.fromkeys(k.lower() for k in keywords))
    if not isinstance(domain, str) or not domain.strip() or len(keywords) < 3:
        raise LLMError("Extraction missing domain or keywords")
    return {
        "domain": domain.strip()[:80],
        "subdomains": _str_list(data.get("subdomains"), max_len=6, item_max=60),
        "keywords": keywords,
    }


OUTLINE_KEYS = [
    "title_options", "abstract_skeleton", "introduction", "related_work_queries",
    "method", "experiments", "expected_results", "conclusion", "scholar_queries",
]


def validate_outline(data):
    if not isinstance(data, dict):
        raise LLMError("Outline is not an object")
    out = {}
    for key in OUTLINE_KEYS:
        if key == "abstract_skeleton":
            val = data.get(key)
            if isinstance(val, list):
                val = " ".join(str(v) for v in val)
            out[key] = (val or "").strip()[:1500] if isinstance(val, str) else ""
        else:
            out[key] = _str_list(data.get(key), max_len=10, item_max=300)
    out["scholar_queries"] = out["scholar_queries"][:5]
    if not out["title_options"] or not out["method"]:
        raise LLMError("Outline missing sections")
    return out


# ---------- prompts ----------

EXTRACT_SYSTEM = (
    "You extract research keywords from a student's project idea. "
    "Reply with ONLY a JSON object of this exact shape: "
    '{"domain": string, "subdomains": [string, ...], "keywords": [string, ...]}. '
    "domain: the broad research area (e.g. 'machine learning', 'wireless communication', 'vlsi'). "
    "subdomains: 2-4 narrower areas. keywords: 8-12 short lowercase technical phrases (1-3 words) "
    "that a conference call-for-papers would use. No venues, no explanations, no extra keys."
)

OUTLINE_SYSTEM = (
    "You help Indian B.Tech/M.Tech students plan a research paper in IMRaD structure. "
    "Be concrete and specific to the student's idea; do not invent results, numbers or citations. "
    "Reply with ONLY a JSON object with these keys: "
    '"title_options" (3 strings), "abstract_skeleton" (one string with [placeholders] for results), '
    '"introduction" (4-6 bullet strings), "related_work_queries" (4-6 search query strings), '
    '"method" (4-7 bullet strings), "experiments" (4-6 bullet strings: datasets, baselines, metrics), '
    '"expected_results" (3-5 bullet strings phrased as hypotheses), "conclusion" (2-4 bullet strings), '
    '"scholar_queries" (exactly 5 Google Scholar query strings for the literature review).'
)


def _fake_extraction(idea):
    words = [w.strip(".,;:()").lower() for w in idea.split() if len(w) > 5]
    kws = list(dict.fromkeys(words))[:10] or ["machine learning", "deep learning", "classification"]
    while len(kws) < 3:
        kws.append("machine learning")
    return {"domain": "machine learning", "subdomains": ["deep learning"], "keywords": kws}


def _fake_outline(idea):
    return validate_outline({
        "title_options": ["[FAKE_LLM] Working title A", "[FAKE_LLM] Working title B", "[FAKE_LLM] Working title C"],
        "abstract_skeleton": "Problem: ... Approach: ... Results: [X]% improvement over [baseline]. Conclusion: ...",
        "introduction": ["Context of the problem", "Gap in existing work", "Your contribution"],
        "related_work_queries": ["survey " + idea[:40]],
        "method": ["Data collection", "Model design", "Training setup"],
        "experiments": ["Dataset", "Baselines", "Metrics"],
        "expected_results": ["Hypothesis 1"],
        "conclusion": ["Summary", "Future work"],
        "scholar_queries": ["query one", "query two", "query three", "query four", "query five"],
    })


def extract_keywords(idea, field):
    if config.FAKE_LLM:
        return _fake_extraction(idea)
    user = f"Engineering branch: {field}\nProject idea:\n\"\"\"{idea}\"\"\""
    t0 = time.monotonic()
    last = None
    for _ in range(2):  # one retry if the model's JSON is off-schema
        try:
            res = validate_extraction(
                chat_json(
                    EXTRACT_SYSTEM,
                    user,
                    temperature=0.1,
                    max_completion_tokens=800,
                    model=config.GROQ_EXTRACT_MODEL,
                )
            )
            log.info("extract_keywords (%s) completed in %.2fs", config.GROQ_EXTRACT_MODEL, time.monotonic() - t0)
            return res
        except LLMError as exc:
            last = exc
            if "All Groq keys failed" in str(exc) or "No GROQ" in str(exc) or "model not found" in str(exc):
                raise
    raise last


def generate_outline(idea, field, extraction):
    if config.FAKE_LLM:
        return _fake_outline(idea)
    user = (
        f"Engineering branch: {field}\nDomain: {extraction['domain']}\n"
        f"Keywords: {', '.join(extraction['keywords'])}\nProject idea:\n\"\"\"{idea}\"\"\""
    )
    t0 = time.monotonic()
    last = None
    for _ in range(2):
        try:
            res = validate_outline(
                chat_json(
                    OUTLINE_SYSTEM,
                    user,
                    temperature=0.4,
                    max_completion_tokens=2500,
                    model=config.GROQ_OUTLINE_MODEL,
                )
            )
            log.info("generate_outline (%s) completed in %.2fs", config.GROQ_OUTLINE_MODEL, time.monotonic() - t0)
            return res
        except LLMError as exc:
            last = exc
            if "All Groq keys failed" in str(exc) or "No GROQ" in str(exc) or "model not found" in str(exc):
                raise
    raise last


def outline_to_markdown(outline, extraction):
    lines = ["# Paper outline", ""]
    lines += [f"_Domain: {extraction['domain']} · Keywords: {', '.join(extraction['keywords'])}_", ""]

    def section(title, items):
        lines.append(f"## {title}")
        lines.extend(f"- {i}" for i in items)
        lines.append("")

    section("Title options", outline["title_options"])
    lines += ["## Abstract (skeleton)", outline["abstract_skeleton"], ""]
    section("1. Introduction", outline["introduction"])
    section("2. Related work: search queries", outline["related_work_queries"])
    section("3. Method", outline["method"])
    section("4. Experiments", outline["experiments"])
    section("5. Expected results (hypotheses, not findings)", outline["expected_results"])
    section("6. Conclusion", outline["conclusion"])
    lines.append("## Google Scholar queries for your literature review")
    for q in outline["scholar_queries"]:
        url = "https://scholar.google.com/scholar?q=" + requests.utils.quote(q)
        lines.append(f"- [{q}]({url})")
    lines += ["", "---", "Generated by Nivaya (nivaya.xyz). Treat this as a starting plan, not finished text."]
    return "\n".join(lines)
