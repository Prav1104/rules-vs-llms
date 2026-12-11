"""Tasks 3-4 - measure every detector family on every problem type.

    python -m project_b.evaluate                       # rules + stats (offline)
    python -m project_b.evaluate --llm --llm-batches 2 --llm-rows 50   # add LLM review (Ollama/Gemini)

For each problem: `--batches` clean batches and the same batches corrupted at
`--rate`. Reports detection rate, false-alarm rate on clean batches, throughput,
cost per million rows and an example alert message.
Writes project_b/results/metrics.json and detection_table.md.
"""
from __future__ import annotations

import argparse
import json
import time
from pathlib import Path

import numpy as np

from common import llm
from project_b import reference
from project_b.data_io import batches, is_real, load
from project_b.detectors import rules, stats
from project_b.detectors.base import PROBLEMS
from project_b.injector import inject

HERE = Path(__file__).resolve().parent
RES = HERE / "results"
REF_PATH = RES / "reference.pkl"
# compute cost for rules/stats: laptop-equivalent vCPU at this $/hour (reporting only)
VCPU_USD_PER_HOUR = 0.05


def get_reference(df, rebuild=False):
    RES.mkdir(exist_ok=True)
    if REF_PATH.exists() and not rebuild:
        return reference.load(REF_PATH)
    t0 = time.time()
    clean = reference.clean(df)
    ref = reference.build(clean)
    reference.save(ref, REF_PATH)
    print(f"reference built from {len(clean):,} clean rows in {time.time() - t0:.1f}s")
    return ref


def score(alert, truth, n_rows, reviewed=None):
    """Row-level recall when the problem has row truth; batch-level hit otherwise."""
    rows = set(truth["rows"])
    if reviewed is not None:
        rows &= set(reviewed)
    det_batch = alert.fired
    recall = len(alert.rows & rows) / len(rows) if rows else None
    return det_batch, recall


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--nrows", type=int, default=300000, help="rows to load")
    ap.add_argument("--batch-size", type=int, default=2000)
    ap.add_argument("--batches", type=int, default=10)
    ap.add_argument("--rate", type=float, default=0.02)
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--llm-batches", type=int, default=2)
    ap.add_argument("--llm-rows", type=int, default=50)
    ap.add_argument("--problems", default="all")
    ap.add_argument("--rebuild-ref", action="store_true")
    a = ap.parse_args()

    df = load(nrows=a.nrows)
    ref = get_reference(df, a.rebuild_ref)
    clean_df = reference.clean(df)
    problems = list(PROBLEMS) if a.problems == "all" else a.problems.split(",")
    fams = {"rules": rules.detect, "stats": stats.detect}
    if a.llm:
        if not llm.llm_available():
            raise SystemExit("--llm given but no LLM backend reachable (start Ollama or set LLM_BACKEND=gemini)")
        from project_b.detectors import llm_review

    # --- false alarms + throughput on clean (and raw) batches, once per family ---
    clean_batches = list(batches(clean_df, a.batch_size, a.batches, seed=100))
    raw_batches = list(batches(df, a.batch_size, a.batches, seed=200))
    fa = {f: {p: {"rows": 0, "batches": 0} for p in problems} for f in fams}
    raw_alert = {f: {p: 0 for p in problems} for f in fams}
    speed = {}
    for f, fn in fams.items():
        t0 = time.perf_counter()
        for b in clean_batches:
            A = fn(b, ref)
            for p in problems:
                fa[f][p]["rows"] += len(A[p].rows)
                fa[f][p]["batches"] += A[p].fired
        dt = time.perf_counter() - t0
        speed[f] = len(clean_batches) * a.batch_size / dt
        for b in raw_batches:
            A = fn(b, ref)
            for p in problems:
                raw_alert[f][p] += len(A[p].rows)

    results = []
    for p in problems:
        for f, fn in fams.items():
            hits, recalls, example = 0, [], ""
            for i, b in enumerate(clean_batches):
                bad, truth = inject(b, p, a.rate, seed=i)
                A = fn(bad, ref)
                det, rec = score(A[p], truth, len(bad))
                hits += det
                if rec is not None:
                    recalls.append(rec)
                example = example or A[p].explain(1)
            n_rows = a.batches * a.batch_size
            results.append({
                "problem": p, "family": f,
                "batch_detection_pct": 100 * hits / a.batches,
                "row_recall_pct": 100 * float(np.mean(recalls)) if recalls else None,
                "false_alarm_batches_pct": 100 * fa[f][p]["batches"] / a.batches,
                "false_alarm_rows_pct": 100 * fa[f][p]["rows"] / n_rows,
                "raw_alert_rows_pct": 100 * raw_alert[f][p] / n_rows,
                "rows_per_sec": speed[f],
                "cost_per_million_usd": 1e6 / speed[f] / 3600 * VCPU_USD_PER_HOUR,
                "example_alert": example[:200],
            })

        if a.llm:
            hits, recalls, example, fa_rows, fa_b, reviewed_n = 0, [], "", 0, 0, 0
            u0 = len(llm.USAGE.calls)
            t0 = time.perf_counter()
            for i, b in enumerate(clean_batches[: a.llm_batches]):
                bad, truth = inject(b, p, a.rate, seed=i)
                A, rev = llm_review.detect(bad, ref, [p], sample_rows=a.llm_rows, seed=i)
                det, rec = score(A[p], truth, len(bad), rev[p])
                hits += det
                if rec is not None:
                    recalls.append(rec)
                example = example or A[p].explain(1)
                A0, rev0 = llm_review.detect(b, ref, [p], sample_rows=a.llm_rows, seed=i)
                fa_rows += len(A0[p].rows)
                fa_b += A0[p].fired
                reviewed_n += len(rev0[p])
            calls = llm.USAGE.calls[u0:]
            dt = time.perf_counter() - t0
            rows_seen = 2 * max(1, reviewed_n)
            cost = sum(c.cost_usd for c in calls)
            results.append({
                "problem": p, "family": "llm",
                "batch_detection_pct": 100 * hits / a.llm_batches,
                "row_recall_pct": 100 * float(np.mean(recalls)) if recalls else None,
                "false_alarm_batches_pct": 100 * fa_b / a.llm_batches,
                "false_alarm_rows_pct": 100 * fa_rows / max(1, reviewed_n),
                "raw_alert_rows_pct": None,
                "rows_per_sec": rows_seen / dt,
                "cost_per_million_usd": cost / rows_seen * 1e6,
                "llm_calls": len(calls),
                "example_alert": example[:200],
                "note": f"LLM saw {a.llm_rows} rows/batch on {a.llm_batches} batches; recall is within the reviewed rows",
            })
        print(f"done {p}")

    RES.mkdir(exist_ok=True)
    meta = {"data": df.attrs.get("source"), "real_data": is_real(df), "rows_loaded": len(df),
            "batch_size": a.batch_size, "batches": a.batches, "rate": a.rate, "llm_model": llm.MODEL if a.llm else None}
    (RES / "metrics.json").write_text(json.dumps({"meta": meta, "results": results}, indent=1))
    md = [f"Data: {meta['data']} ({'REAL' if meta['real_data'] else 'SYNTHETIC - dev only'}), "
          f"{a.batches} batches x {a.batch_size} rows, injection rate {a.rate}", "",
          "| Problem | Family | Batch detection | Row recall | False-alarm batches | False-alarm rows | Raw-data alert rows | Rows/s | $ / 1M rows | Example alert |",
          "|---|---|---|---|---|---|---|---|---|---|"]
    fmt = lambda v, s="%": "-" if v is None else f"{v:.1f}{s}"  # noqa: E731
    for r in results:
        md.append(f"| {PROBLEMS[r['problem']]} | {r['family']} | {fmt(r['batch_detection_pct'])} | {fmt(r['row_recall_pct'])} | "
                  f"{fmt(r['false_alarm_batches_pct'])} | {r['false_alarm_rows_pct']:.3f}% | {fmt(r['raw_alert_rows_pct'])} | "
                  f"{r['rows_per_sec']:,.0f} | ${r['cost_per_million_usd']:.4f} | {r['example_alert'].replace('|', '/')[:90]} |")
    (RES / "detection_table.md").write_text("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main()
