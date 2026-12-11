"""Thin Gemini wrapper shared by Project A and Project B.

Features
- Reads GEMINI_API_KEY / GEMINI_MODEL from the environment (or a .env file).
- temperature=0 + JSON output mode by default.
- Client-side rate limiting (GEMINI_RPM) so the free tier is not exceeded.
- Retries with backoff on 429 / 5xx.
- Optional on-disk cache (keyed by model+prompt) so re-running the
  "single command" does not burn free-tier quota. The determinism test
  bypasses the cache on purpose.
- Records token usage and latency for every call so cost per 1,000 requests /
  per million rows can be computed (free tier = $0 actually spent, so cost is
  reported at the *paid* list price configured in GEMINI_PRICE_IN/OUT).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from dataclasses import dataclass, field
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
CACHE_DIR = ROOT / ".llm_cache"


def _load_dotenv() -> None:
    env = ROOT / ".env"
    if not env.exists():
        return
    for line in env.read_text().splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))


_load_dotenv()

# LLM_BACKEND: "ollama" (local, offline - default), "gemini" (online, free tier),
# or "none" (LLM parts are skipped; everything rule/stat based still runs).
BACKEND = os.environ.get("LLM_BACKEND", "ollama").lower()
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:7b-instruct")
MODEL = os.environ.get("GEMINI_MODEL", "gemini-2.5-flash") if BACKEND == "gemini" else OLLAMA_MODEL
RPM = float(os.environ.get("GEMINI_RPM", "8"))  # stay under the free-tier limit
# Paid list prices in USD per 1M tokens, used only for *reporting* cost.
PRICE_IN = float(os.environ.get("GEMINI_PRICE_IN", "0.30"))
PRICE_OUT = float(os.environ.get("GEMINI_PRICE_OUT", "2.50"))


@dataclass
class LLMResult:
    text: str
    data: object | None
    tokens_in: int
    tokens_out: int
    latency_s: float
    cached: bool

    @property
    def cost_usd(self) -> float:
        return self.tokens_in / 1e6 * PRICE_IN + self.tokens_out / 1e6 * PRICE_OUT


@dataclass
class UsageLog:
    calls: list = field(default_factory=list)

    def add(self, r: LLMResult) -> None:
        self.calls.append(r)

    def summary(self) -> dict:
        n = len(self.calls) or 1
        return {
            "calls": len(self.calls),
            "tokens_in": sum(c.tokens_in for c in self.calls),
            "tokens_out": sum(c.tokens_out for c in self.calls),
            "cost_usd": sum(c.cost_usd for c in self.calls),
            "avg_latency_s": sum(c.latency_s for c in self.calls) / n,
        }


USAGE = UsageLog()
_last_call = 0.0
_client = None


def _get_client():
    global _client
    if _client is None:
        key = os.environ.get("GEMINI_API_KEY")
        if not key:
            raise RuntimeError(
                "GEMINI_API_KEY is not set. Copy .env.example to .env and add your free-tier key."
            )
        from google import genai  # pip install google-genai

        _client = genai.Client(api_key=key)
    return _client


def _throttle() -> None:
    global _last_call
    gap = 60.0 / RPM
    wait = _last_call + gap - time.time()
    if wait > 0:
        time.sleep(wait)
    _last_call = time.time()


def extract_json(text: str):
    """Best-effort JSON extraction (handles ```json fences)."""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*(.*?)```", text, re.S)
    if m:
        text = m.group(1)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        m = re.search(r"(\{.*\}|\[.*\])", text, re.S)
        if m:
            try:
                return json.loads(m.group(1))
            except json.JSONDecodeError:
                return None
    return None


def call(
    prompt: str,
    *,
    system: str | None = None,
    json_mode: bool = True,
    use_cache: bool = True,
    temperature: float = 0.0,
    max_retries: int = 5,
) -> LLMResult:
    key = hashlib.sha256(f"{MODEL}|{system}|{temperature}|{prompt}".encode()).hexdigest()
    cache_file = CACHE_DIR / f"{key}.json"
    if use_cache and cache_file.exists():
        d = json.loads(cache_file.read_text())
        r = LLMResult(d["text"], extract_json(d["text"]) if json_mode else None,
                      d["tokens_in"], d["tokens_out"], d["latency_s"], True)
        USAGE.add(r)
        return r

    if BACKEND == "none":
        raise RuntimeError("LLM_BACKEND=none - LLM step skipped")
    if BACKEND == "ollama":
        return _call_ollama(prompt, system, json_mode, temperature, cache_file)

    from google.genai import types

    cfg = types.GenerateContentConfig(
        temperature=temperature,
        system_instruction=system,
        response_mime_type="application/json" if json_mode else "text/plain",
    )
    delay = 5.0
    for attempt in range(max_retries):
        _throttle()
        t0 = time.time()
        try:
            resp = _get_client().models.generate_content(model=MODEL, contents=prompt, config=cfg)
            latency = time.time() - t0
            text = resp.text or ""
            um = getattr(resp, "usage_metadata", None)
            tin = getattr(um, "prompt_token_count", 0) or 0
            tout = (getattr(um, "candidates_token_count", 0) or 0) + (
                getattr(um, "thoughts_token_count", 0) or 0)
            r = LLMResult(text, extract_json(text) if json_mode else None, tin, tout, latency, False)
            CACHE_DIR.mkdir(exist_ok=True)
            cache_file.write_text(json.dumps(
                {"text": text, "tokens_in": tin, "tokens_out": tout, "latency_s": latency}))
            USAGE.add(r)
            return r
        except Exception as e:  # noqa: BLE001 - SDK raises several error types
            msg = str(e)
            if attempt < max_retries - 1 and any(s in msg for s in ("429", "500", "503", "RESOURCE_EXHAUSTED", "UNAVAILABLE")):
                time.sleep(delay)
                delay *= 2
                continue
            raise
    raise RuntimeError("unreachable")


def _call_ollama(prompt, system, json_mode, temperature, cache_file) -> LLMResult:
    """Local model through Ollama's HTTP API - no internet needed after `ollama pull`."""
    import urllib.request

    body = {"model": OLLAMA_MODEL, "prompt": prompt, "stream": False,
            "options": {"temperature": temperature, "seed": 0}}
    if system:
        body["system"] = system
    if json_mode:
        body["format"] = "json"
    req = urllib.request.Request(f"{OLLAMA_URL}/api/generate", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json"})
    t0 = time.time()
    with urllib.request.urlopen(req, timeout=600) as resp:
        d = json.loads(resp.read())
    latency = time.time() - t0
    text = d.get("response", "")
    tin, tout = d.get("prompt_eval_count", 0), d.get("eval_count", 0)
    r = LLMResult(text, extract_json(text) if json_mode else None, tin, tout, latency, False)
    CACHE_DIR.mkdir(exist_ok=True)
    cache_file.write_text(json.dumps({"text": text, "tokens_in": tin, "tokens_out": tout, "latency_s": latency}))
    USAGE.add(r)
    return r


def llm_available() -> bool:
    """True if the configured backend can be reached right now."""
    if BACKEND == "none":
        return False
    if BACKEND == "gemini":
        return bool(os.environ.get("GEMINI_API_KEY"))
    import urllib.request
    try:
        urllib.request.urlopen(f"{OLLAMA_URL}/api/tags", timeout=2)
        return True
    except Exception:  # noqa: BLE001
        return False
