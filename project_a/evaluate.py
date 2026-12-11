"""Task 4 + Task 5 measurements for Project A.

    python -m project_a.evaluate                       # offline: impl A (+C if compiled & reviewed), parser (rules)
    python -m project_a.evaluate --impl a,b,c --llm-limit 30   # include LLM parts (needs Ollama or Gemini)
    python -m project_a.evaluate --fy 2025-26          # Task 5: after the law change
    python -m project_a.evaluate --stale               # Task 5: FY25-26 cases on FY24-25 rules (silent failures)

Writes project_a/results/metrics_<fy>.json and table_<fy>.md.
"""
from __future__ import annotations

import argparse
import json
import statistics
import time
from pathlib import Path

from common import llm
from project_a import engine, engine_llm, parser
from project_a.models import TaxInput

HERE = Path(__file__).resolve().parent
RES = HERE / "results"


def load_cases(fy: str) -> list[dict]:
    return json.loads((HERE / "tests" / f"cases_fy{fy.replace('-', '_')}.json").read_text())


def _p95(xs):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(0.95 * len(xs)))] if xs else None


def run_impl(name: str, cases: list[dict], fy: str, repeats: int, repeat_cases: int, rules_fy: str | None = None) -> dict:
    """name in {'a','b','c'}. rules_fy lets us run *stale* rules on new cases."""
    if name == "a":
        rules = engine.load_rules(rules_fy or fy, "rules")
        fn = lambda inp, uc=True: engine.compute(inp, rules, allow_stale=(rules_fy is not None))          # noqa: E731
        trace = lambda r: engine.is_traceable(r)                      # noqa: E731
    elif name == "c":
        rules = engine.load_rules(rules_fy or fy, "compiled")
        fn = lambda inp, uc=True: engine.compute(inp, rules, allow_stale=(rules_fy is not None))          # noqa: E731
        trace = lambda r: engine.is_traceable(r)                      # noqa: E731
    else:
        fn = lambda inp, uc=True: engine_llm.compute(inp, use_cache=uc)  # noqa: E731
        trace = lambda r: engine_llm.is_traceable(r, fy)              # noqa: E731

    start_calls = len(llm.USAGE.calls)
    exact = {"old": 0, "new": 0}
    both, traced, errors, lat, failures = 0, 0, 0, [], []
    for c in cases:
        inp = TaxInput.from_dict(c["input"])
        t0 = time.perf_counter()
        try:
            r = fn(inp)
        except Exception as e:  # noqa: BLE001
            errors += 1
            failures.append({"id": c["id"], "error": repr(e)[:200]})
            continue
        lat.append(r.get("latency_s") or (time.perf_counter() - t0))
        ok = {}
        for reg in ("old", "new"):
            got = r[reg]["tax"]
            ok[reg] = got is not None and abs(got - c["expected"][reg]) < 0.5
            exact[reg] += ok[reg]
        both += all(ok.values())
        traced += bool(trace(r))
        if not all(ok.values()):
            failures.append({"id": c["id"], "tag": c["tag"], "expected": c["expected"],
                             "got": {k: r[k]["tax"] for k in ("old", "new")}})

    # determinism: same input N times (LLM: cache bypassed)
    det_inputs = cases[:repeat_cases]
    deterministic = 0
    for c in det_inputs:
        inp = TaxInput.from_dict(c["input"])
        outs = set()
        for _ in range(repeats):
            try:
                r = fn(inp, False)
                outs.add((r["old"]["tax"], r["new"]["tax"]))
            except Exception:  # noqa: BLE001
                outs.add(("error",))
        deterministic += len(outs) == 1

    calls = llm.USAGE.calls[start_calls:]
    n = len(cases)
    cost_per_1k = (sum(c.cost_usd for c in calls) / max(1, len(calls)) * 1000) if name == "b" else 0.0
    return {
        "impl": name, "fy_cases": fy, "rules_fy": rules_fy or fy, "n": n, "errors": errors,
        "exact_old_pct": 100 * exact["old"] / n, "exact_new_pct": 100 * exact["new"] / n,
        "exact_both_pct": 100 * both / n,
        "silent_wrong": len([f for f in failures if "error" not in f]),
        "deterministic_inputs": f"{deterministic}/{len(det_inputs)} identical over {repeats} runs",
        "latency_mean_ms": 1000 * statistics.mean(lat) if lat else None,
        "latency_p95_ms": 1000 * _p95(lat) if lat else None,
        "cost_per_1000_usd": cost_per_1k,
        "traceable_pct": 100 * traced / max(1, n - errors),
        "failures": failures[:50],
    }


def eval_parser(mode: str, limit: int | None = None) -> dict:
    D = json.loads((HERE / "tests" / "descriptions.json").read_text())[:limit]
    ok, asked_ok, asked_n, wrong_guess, lat = 0, 0, 0, 0, []
    rows = []
    for d in D:
        t0 = time.perf_counter()
        try:
            r = parser.parse(d["text"], mode)
        except Exception as e:  # noqa: BLE001
            rows.append({"text": d["text"], "error": repr(e)[:200]})
            continue
        lat.append(time.perf_counter() - t0)
        e = d["expected"]
        if e["ready"]:
            good = r["ready"] and all(
                (abs(float(r["fields"].get(k) or 0) - v) < 1) if isinstance(v, (int, float)) and not isinstance(v, bool)
                else r["fields"].get(k) == v for k, v in e["fields"].items())
        else:
            asked_n += 1
            good = not r["ready"]
            asked_ok += good
            wrong_guess += r["ready"]           # guessed instead of asking = the dangerous failure
        ok += good
        if not good:
            rows.append({"text": d["text"], "expected": e, "ready": r["ready"], "questions": r["questions"],
                         "fields": r["fields"]})
    return {"mode": mode, "n": len(D), "correct_pct": 100 * ok / len(D),
            "asked_when_needed": f"{asked_ok}/{asked_n}", "guessed_instead_of_asking": wrong_guess,
            "latency_mean_ms": 1000 * statistics.mean(lat) if lat else None, "failures": rows}


def table(results: list[dict], parsers: list[dict]) -> str:
    out = ["| Impl | Cases | Rupee-exact (both regimes) | Errors | Silent wrong | Deterministic | Mean latency | p95 | Cost / 1k req | Traceable |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    names = {"a": "A hand-coded rules", "b": "B LLM at query time", "c": "C LLM-compiled rules"}
    for r in results:
        out.append(f"| {names[r['impl']]} (rules {r['rules_fy']}) | {r['n']} | {r['exact_both_pct']:.1f}% | {r['errors']} | "
                   f"{r['silent_wrong']} | {r['deterministic_inputs']} | {r['latency_mean_ms'] or 0:.2f} ms | "
                   f"{r['latency_p95_ms'] or 0:.2f} ms | ${r['cost_per_1000_usd']:.4f} | {r['traceable_pct']:.0f}% |")
    if parsers:
        out += ["", "| Parser | Descriptions | Correct | Asked when needed | Guessed instead of asking | Mean latency |",
                "|---|---|---|---|---|---|"]
        for p in parsers:
            out.append(f"| {p['mode']} | {p['n']} | {p['correct_pct']:.0f}% | {p['asked_when_needed']} | "
                       f"{p['guessed_instead_of_asking']} | {p['latency_mean_ms'] or 0:.1f} ms |")
    return "\n".join(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--impl", default="a,c")
    ap.add_argument("--fy", default="2024-25")
    ap.add_argument("--llm-limit", type=int, default=30, help="cases sent to the LLM (free-tier budget)")
    ap.add_argument("--repeats", type=int, default=10)
    ap.add_argument("--repeat-cases", type=int, default=5)
    ap.add_argument("--parser", default="rules", help="comma list of rules,llm,hybrid or '' to skip")
    ap.add_argument("--stale", action="store_true", help="run FY2025-26 cases on FY2024-25 rules")
    a = ap.parse_args()

    cases = load_cases("2025-26" if a.stale else a.fy)
    results = []
    for name in a.impl.split(","):
        name = name.strip()
        if name in ("b", "c") or "llm" in a.parser:
            pass
        if name == "b" and not llm.llm_available():
            print("skip B: no LLM backend reachable (start Ollama or set LLM_BACKEND=gemini + key)")
            continue
        if name == "c":
            try:
                engine.load_rules(a.fy, "compiled")
            except Exception as e:  # noqa: BLE001
                print(f"skip C: {e}")
                continue
        subset = cases[: a.llm_limit] if name == "b" else cases
        print(f"running impl {name} on {len(subset)} cases ...")
        results.append(run_impl(name, subset, "2025-26" if a.stale else a.fy, a.repeats,
                                min(a.repeat_cases, len(subset)), rules_fy="2024-25" if a.stale else None))

    parsers = []
    for mode in [m for m in a.parser.split(",") if m]:
        if mode != "rules" and not llm.llm_available():
            print(f"skip parser '{mode}': no LLM backend")
            continue
        parsers.append(eval_parser(mode))

    RES.mkdir(exist_ok=True)
    tag = ("stale_" if a.stale else "") + a.fy.replace("-", "_")
    (RES / f"metrics_{tag}.json").write_text(json.dumps({"impls": results, "parsers": parsers,
                                                         "llm_usage": llm.USAGE.summary()}, indent=1, default=str))
    md = table(results, parsers)
    (RES / f"table_{tag}.md").write_text(md + "\n")
    print(md)


if __name__ == "__main__":
    main()
