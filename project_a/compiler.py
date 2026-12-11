"""Implementation C - LLM-compiled rules.

Step 1 (once, needs an LLM):   python -m project_a.compiler compile --fy 2024-25
    The LLM reads rule_text/fy2024_25.md and emits a JSON rule file in the
    schema the deterministic engine understands -> compiled/fy2024_25.json
    (+ a .raw.txt copy of the model output for the audit trail).
Step 2 (human review):          python -m project_a.compiler review --fy 2024-25
    Validates the schema and prints a field-by-field diff against the
    hand-coded rules. Fix or accept, then mark it reviewed:
                                python -m project_a.compiler approve --fy 2024-25
Step 3 (runtime, offline):      engine.compute(inp, source="compiled")
    No LLM at query time. The engine refuses unreviewed files.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

from common import llm
from project_a.engine import load_rules

HERE = Path(__file__).resolve().parent
OUT = HERE / "compiled"

SCHEMA_DOC = """Output ONE JSON object with this schema (numbers are rupees or fractions, e.g. 5% = 0.05):
{
 "fy": "YYYY-YY", "ay": "YYYY-YY", "sources": [str],
 "cess": {"rate": number, "clause": str},
 "rounding": {"income_to_nearest": int, "tax_to_nearest": int, "clause_income": str, "clause_tax": str},
 "regimes": {
  "old": REGIME, "new": REGIME
 }
}
REGIME = {
 "standard_deduction": {"amount": number, "clause": str},
 "slabs": {"below_60": [SLAB...], "60_to_79": [SLAB...], "80_plus": [SLAB...]}   (old regime)
          or {"all": [SLAB...]}                                                    (new regime),
 "slab_clause": str,
 "rebate_87a": {"income_limit": number, "max_rebate": number, "marginal_relief": bool, "clause": str},
 "surcharge": {"bands": [{"above": number, "rate": number}], "marginal_relief": bool, "clause": str},
 "deductions": {
   "hra": {"allowed": bool, "metro_pct": number, "non_metro_pct": number, "rent_excess_pct": number, "metro_cities": [str], "clause": str},
   "80c": {"allowed": bool, "cap": number, "clause": str},
   "80ccd_1b": {"allowed": bool, "cap": number, "clause": str},
   "80d_self": {"allowed": bool, "cap": number, "cap_senior": number, "clause": str},
   "80d_parents": {"allowed": bool, "cap": number, "cap_senior": number, "clause": str},
   "24b": {"allowed": bool, "cap": number, "clause": str}
 }
}
SLAB = {"upto": number or null (null = no upper limit), "rate": number}. Slabs are ascending and contiguous.
For a deduction that is not allowed in a regime set "allowed": false and only give "clause".
Every "clause" must be copied exactly from the [bracketed] clause IDs in the rule text."""

PROMPT = """Convert the following tax rule text into executable JSON rules.

RULE TEXT:
{rules}

{schema}"""


def compile_fy(fy: str) -> Path:
    text = (HERE / "rule_text" / f"fy{fy.replace('-', '_')}.md").read_text()
    r = llm.call(PROMPT.format(rules=text, schema=SCHEMA_DOC), use_cache=False)
    OUT.mkdir(exist_ok=True)
    stem = f"fy{fy.replace('-', '_')}"
    (OUT / f"{stem}.raw.txt").write_text(r.text)
    data = r.data if isinstance(r.data, dict) else {}
    data["_reviewed"] = False
    data["_compile_meta"] = {"model": llm.MODEL, "tokens_in": r.tokens_in, "tokens_out": r.tokens_out,
                             "latency_s": r.latency_s}
    p = OUT / f"{stem}.json"
    p.write_text(json.dumps(data, indent=2))
    print(f"wrote {p} ({r.latency_s:.1f}s). Now run: python -m project_a.compiler review --fy {fy}")
    return p


def validate(d: dict) -> list[str]:
    errs = []
    try:
        for reg in ("old", "new"):
            g = d["regimes"][reg]
            for k in ("standard_deduction", "slabs", "slab_clause", "rebate_87a", "surcharge", "deductions"):
                if k not in g:
                    errs.append(f"{reg}: missing {k}")
            for name, slabs in g.get("slabs", {}).items():
                ups = [s["upto"] for s in slabs]
                if ups[-1] is not None:
                    errs.append(f"{reg}.{name}: last slab must have upto=null")
                if any(a >= b for a, b in zip(ups[:-2], ups[1:-1])):
                    errs.append(f"{reg}.{name}: slabs not ascending")
            for dk in ("hra", "80c", "80ccd_1b", "80d_self", "80d_parents", "24b"):
                if dk not in g.get("deductions", {}):
                    errs.append(f"{reg}: missing deduction {dk}")
        d["cess"]["rate"], d["rounding"]["income_to_nearest"]
    except (KeyError, TypeError, IndexError) as e:
        errs.append(f"schema error: {e!r}")
    return errs


def diff(a, b, path=""):
    """Yield (path, hand_coded, compiled) for every differing leaf (clause text ignored)."""
    if isinstance(a, dict) and isinstance(b, dict):
        for k in sorted(set(a) | set(b)):
            if k.startswith("_") or k in ("clause", "slab_clause", "sources", "clause_income", "clause_tax"):
                continue
            yield from diff(a.get(k), b.get(k), f"{path}.{k}")
    elif isinstance(a, list) and isinstance(b, list) and len(a) == len(b):
        for i, (x, y) in enumerate(zip(a, b)):
            yield from diff(x, y, f"{path}[{i}]")
    elif a != b and not (isinstance(a, (int, float)) and isinstance(b, (int, float)) and float(a) == float(b)):
        yield path, a, b


def review(fy: str) -> int:
    comp = load_rules(fy, "compiled", allow_unreviewed=True)
    errs = validate(comp)
    for e in errs:
        print("SCHEMA:", e)
    diffs = list(diff(load_rules(fy, "rules"), comp))
    for p, a, b in diffs:
        print(f"DIFF {p}: hand-coded={a!r} compiled={b!r}")
    print(f"{len(errs)} schema errors, {len(diffs)} value differences vs hand-coded rules")
    return len(errs) + len(diffs)


def approve(fy: str) -> None:
    p = OUT / f"fy{fy.replace('-', '_')}.json"
    d = json.loads(p.read_text())
    if validate(d):
        raise SystemExit("schema errors - fix before approving")
    d["_reviewed"] = True
    p.write_text(json.dumps(d, indent=2))
    print("approved", p)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["compile", "review", "approve"])
    ap.add_argument("--fy", default="2024-25")
    a = ap.parse_args()
    {"compile": compile_fy, "review": review, "approve": approve}[a.cmd](a.fy)
