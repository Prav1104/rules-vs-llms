"""Task 5 - the hybrid data-quality pipeline.

Cheap rules on every row -> statistics per batch -> LLM only on rows already
flagged (never on the whole batch). Detector choice per problem comes from
pipeline_config.json (set it from evaluate.py's measurements).

    python -m project_b.pipeline                  # offline; LLM steps are skipped and reported
    python -m project_b.pipeline --llm            # with Ollama/Gemini confirmation
    python -m project_b.pipeline --file new_batch.csv   # check one real batch, print alerts
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from common import llm
from project_b import reference
from project_b.data_io import batches, load
from project_b.detectors import rules, stats
from project_b.detectors.base import PROBLEMS, Alert
from project_b.evaluate import RES, get_reference
from project_b.injector import inject

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / "pipeline_config.json").read_text())


def run_batch(batch, ref, use_llm: bool, cfg=CFG) -> tuple[dict[str, Alert], dict]:
    t0 = time.perf_counter()
    R = rules.detect(batch, ref)
    t_rules = time.perf_counter() - t0
    S = stats.detect(batch, ref)
    t_stats = time.perf_counter() - t0 - t_rules
    out, llm_rows, budget = {}, 0, cfg["max_llm_rows_per_batch"]
    for p, mode in cfg["problems"].items():
        a = Alert(p, "hybrid")
        r, s = R[p], S[p]
        if mode == "rules":
            src = [r]
        elif mode == "stats":
            src = [s]
        elif mode == "union":
            src = [r, s]
        else:
            src = [r] if mode == "rules_or_llm_confirmed_stats" else []
            cand = s.rows - (r.rows if mode == "rules_or_llm_confirmed_stats" else set())
            if cand and use_llm and budget > 0:
                from project_b.detectors.llm_review import review_rows
                cand = sorted(cand)[:budget]
                budget -= len(cand)
                llm_rows += len(cand)
                ok, msgs = review_rows(batch, cand, p)
                a.rows |= ok
                a.messages += [f"LLM confirmed {len(ok)}/{len(cand)} statistical flags"] + msgs
            elif cand:
                a.rows |= cand          # no LLM available: fall back to the statistical flags, say so
                a.messages.append(f"{len(cand)} statistical flags NOT LLM-confirmed (LLM off)")
        for x in src:
            a.rows |= x.rows
            a.batch_flag |= x.batch_flag
            a.messages += x.messages
        out[p] = a
    timing = {"rules_s": t_rules, "stats_s": t_stats, "total_s": time.perf_counter() - t0, "llm_rows": llm_rows}
    return out, timing


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nrows", type=int, default=300000)
    ap.add_argument("--batch-size", type=int, default=2000)
    ap.add_argument("--batches", type=int, default=5)
    ap.add_argument("--rate", type=float, default=0.02)
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--file", help="run the pipeline on one CSV batch and print alerts")
    a = ap.parse_args()
    use_llm = a.llm and llm.llm_available()
    if a.llm and not use_llm:
        print("LLM backend not reachable - running without LLM confirmation")

    df = load(nrows=a.nrows)
    ref = get_reference(df)
    if a.file:
        b = load(Path(a.file))
        A, t = run_batch(b, ref, use_llm)
        for p, al in A.items():
            if al.fired:
                print(f"[{PROBLEMS[p]}] {len(al.rows)} rows :: {al.explain()}")
        print(t)
        return

    clean_df = reference.clean(df)
    u0 = len(llm.USAGE.calls)
    rows_total, secs, res = 0, 0.0, {p: {"hit": 0, "rec": [], "fa_rows": 0, "fa_b": 0} for p in PROBLEMS}
    cb = list(batches(clean_df, a.batch_size, a.batches, seed=300))
    for i, b in enumerate(cb):
        A0, t = run_batch(b, ref, use_llm)
        rows_total += len(b)
        secs += t["total_s"]
        for p in PROBLEMS:
            res[p]["fa_rows"] += len(A0[p].rows)
            res[p]["fa_b"] += A0[p].fired
        for p in PROBLEMS:
            bad, truth = inject(b, p, a.rate, seed=i)
            A, t = run_batch(bad, ref, use_llm)
            rows_total += len(bad)
            secs += t["total_s"]
            res[p]["hit"] += A[p].fired
            if truth["rows"]:
                res[p]["rec"].append(len(A[p].rows & truth["rows"]) / len(truth["rows"]))
    calls = llm.USAGE.calls[u0:]
    llm_cost = sum(c.cost_usd for c in calls)
    llm_secs = sum(c.latency_s for c in calls if not c.cached)
    summary = {"rows_processed": rows_total, "seconds": secs, "rows_per_sec": rows_total / secs,
               "llm_calls": len(calls), "llm_cost_usd": llm_cost, "llm_used": use_llm,
               "llm_cost_per_million_rows_usd": llm_cost / rows_total * 1e6,
               "llm_seconds": llm_secs}
    lines = ["| Problem | Mode | Batch detection | Row recall | False-alarm batches | False-alarm rows |", "|---|---|---|---|---|---|"]
    for p, r in res.items():
        rec = f"{100 * np.mean(r['rec']):.1f}%" if r["rec"] else "-"
        lines.append(f"| {PROBLEMS[p]} | {CFG['problems'][p]} | {100 * r['hit'] / a.batches:.0f}% | {rec} | "
                     f"{100 * r['fa_b'] / a.batches:.0f}% | {100 * r['fa_rows'] / (a.batches * a.batch_size):.3f}% |")
    lines += ["", "```", json.dumps(summary, indent=1), "```"]
    RES.mkdir(exist_ok=True)
    (RES / "pipeline_table.md").write_text("\n".join(lines) + "\n")
    (RES / "pipeline_summary.json").write_text(json.dumps(summary, indent=1))
    print("\n".join(lines))


if __name__ == "__main__":
    main()
