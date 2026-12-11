"""Implementation B - LLM at query time.

For every request the LLM receives the rule text for the FY plus the
structured input, and must return the computation as JSON with a clause ID
on every line. Nothing is computed in Python except parsing the answer.
"""
from __future__ import annotations

import json
from pathlib import Path

from common import llm
from project_a.models import TaxInput

HERE = Path(__file__).resolve().parent

SYSTEM = (
    "You are an Indian income-tax calculator. Use ONLY the rule text given. "
    "Compute exactly, step by step, to the rupee. Return JSON only."
)

TEMPLATE = """RULE TEXT:
{rules}

TAXPAYER (annual amounts in rupees; metro=true means Delhi/Mumbai/Kolkata/Chennai):
{inp}

Compute the tax under BOTH the old and the new regime. Return JSON exactly in this shape:
{{
  "old": {{"lines": [{{"step": str, "amount": number, "clause": "<clause ID from the rule text>"}}], "taxable_income": number, "tax": number}},
  "new": {{"lines": [...], "taxable_income": number, "tax": number}},
  "recommended": "old" | "new",
  "explanation": str
}}
"tax" is the final tax payable after rebate, surcharge, cess and rounding."""


def rule_text(fy: str) -> str:
    return (HERE / "rule_text" / f"fy{fy.replace('-', '_')}.md").read_text()


def compute(inp: TaxInput, use_cache: bool = True) -> dict:
    prompt = TEMPLATE.format(rules=rule_text(inp.fy), inp=json.dumps(inp.to_dict(), indent=1))
    r = llm.call(prompt, system=SYSTEM, use_cache=use_cache)
    d = r.data if isinstance(r.data, dict) else {}
    out = {"fy": inp.fy, "raw_ok": bool(d), "latency_s": r.latency_s, "cost_usd": r.cost_usd}
    for reg in ("old", "new"):
        part = d.get(reg) or {}
        try:
            tax = float(part.get("tax"))
        except (TypeError, ValueError):
            tax = None
        out[reg] = {"tax": tax, "taxable_income": part.get("taxable_income"), "lines": part.get("lines") or []}
    out["recommended"] = d.get("recommended")
    out["explanation"] = d.get("explanation", "")
    return out


def is_traceable(result: dict, fy: str) -> bool:
    """Every line must cite a clause ID that actually exists in the rule text."""
    text = rule_text(fy)
    lines = [l for r in ("old", "new") for l in result[r]["lines"]]
    return bool(lines) and all(isinstance(l, dict) and l.get("clause") and str(l["clause"]) in text for l in lines)
