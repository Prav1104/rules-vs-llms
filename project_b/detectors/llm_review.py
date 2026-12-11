"""Family (c): LLM review - per-row chunks for semantic problems, batch summaries for
schema-level ones. Only the columns relevant to each problem are sent (cost discipline).

The LLM sees at most `sample_rows` rows per batch (default 100), so its recall on
the full batch is bounded by the sample - evaluate.py reports both.
"""
from __future__ import annotations

import json

import numpy as np
import pandas as pd

from common import llm
from project_b.detectors.base import PROBLEMS, Alert

RELEVANT = {
    "c_date_format_switch": ["created_date", "closed_date"],
    "d_latlon_swap": ["latitude", "longitude", "borough"],
    "e_exact_duplicates": None,  # all columns
    "f_near_duplicates": ["unique_key", "created_date", "complaint_type", "descriptor", "incident_zip", "incident_address"],
    "h_closed_before_created": ["created_date", "closed_date", "status"],
    "i_zip_borough_mismatch": ["incident_zip", "borough", "city"],
    "j_complaint_descriptor_mismatch": ["agency", "complaint_type", "descriptor"],
    "k_resolution_status_contradiction": ["status", "resolution_description"],
    "l_pii_in_text": ["descriptor", "resolution_description", "incident_address"],
}
HINT = {
    "d_latlon_swap": "NYC latitude is about 40.5-40.9 and longitude about -74.3 to -73.7.",
    "i_zip_borough_mismatch": "Use your knowledge of NYC ZIP codes.",
    "l_pii_in_text": "PII = personal phone numbers, emails or people's names. Agency names and street addresses of the incident are NOT PII.",
    "k_resolution_status_contradiction": "Flag only clear contradictions, e.g. status Open but text says the issue was resolved/closed, or status Closed but text says work is still pending.",
}
CHUNK = 25


def _rows_prompt(problem: str, rows: list[dict]) -> str:
    return (f"You are a data-quality reviewer for NYC 311 service requests.\n"
            f"Problem to look for: {PROBLEMS[problem]}.\n{HINT.get(problem, '')}\n"
            f"Rows (JSON lines, '_id' is the row id):\n" + "\n".join(json.dumps(r, default=str) for r in rows) +
            '\n\nReturn JSON: {"flagged": [{"id": <_id>, "reason": "<short reason>"}]} (empty list if none).')


def _batch_prompt(problem: str, batch: pd.DataFrame, ref) -> str:
    summary = {"expected_columns": {c: ref.dtypes[c] for c in ref.columns},
               "observed_columns": {c: str(t) for c, t in batch.dtypes.items()}}
    if problem == "g_null_spike_agency" and "agency" in batch.columns:
        nulls = batch.isna().groupby(batch["agency"]).mean().round(2)
        summary["null_rate_by_agency_this_batch"] = nulls.to_dict(orient="index")
        summary["usual_null_rate_by_agency"] = {f"{a}|{c}": round(v, 2) for (a, c), v in ref.agency_null.items()
                                               if a in set(batch["agency"])}
    summary["sample_rows"] = batch.head(5).astype(str).to_dict(orient="records")
    return (f"You are a data-quality reviewer. Does this batch show the problem: {PROBLEMS[problem]}?\n"
            f"{json.dumps(summary, default=str)[:12000]}\n\n"
            'Return JSON: {"problem_present": true|false, "reason": "<short reason>"}')


def detect(batch: pd.DataFrame, ref, problems: list[str] | None = None, sample_rows: int = 100,
           seed: int = 0) -> tuple[dict[str, Alert], dict]:
    """Returns alerts and {problem: list_of_reviewed_row_ids} (the sample)."""
    problems = problems or list(PROBLEMS)
    rng = np.random.default_rng(seed)
    n = len(batch)
    sample = np.sort(rng.choice(n, size=min(sample_rows, n), replace=False))
    A, reviewed = {}, {}
    for p in problems:
        a = Alert(p, "llm")
        if p in ("a_column_renamed_dropped", "b_type_change", "g_null_spike_agency"):
            r = llm.call(_batch_prompt(p, batch, ref))
            d = r.data if isinstance(r.data, dict) else {}
            if d.get("problem_present"):
                a.batch_flag = True
                a.messages.append(str(d.get("reason", ""))[:300])
            reviewed[p] = list(range(n))
        else:
            cols = [c for c in (RELEVANT.get(p) or list(batch.columns)) if c in batch.columns]
            ids = sample
            if p in ("e_exact_duplicates", "f_near_duplicates", "c_date_format_switch"):
                # neighbours matter: review contiguous windows in time order instead of a random sample
                start = int(rng.integers(0, max(1, n - sample_rows)))
                ids = np.arange(start, min(n, start + sample_rows))
            reviewed[p] = list(map(int, ids))
            for i in range(0, len(ids), CHUNK):
                chunk = ids[i:i + CHUNK]
                rows = [{"_id": int(j), **batch.loc[int(j), cols].to_dict()} for j in chunk]
                r = llm.call(_rows_prompt(p, rows))
                d = r.data if isinstance(r.data, dict) else {}
                for f in d.get("flagged", []) or []:
                    try:
                        fid = int(f.get("id") if isinstance(f, dict) else f)
                    except (TypeError, ValueError):
                        continue
                    if fid in set(map(int, chunk)):
                        a.rows.add(fid)
                        if len(a.messages) < 5 and isinstance(f, dict):
                            a.messages.append(f"row {fid}: {str(f.get('reason', ''))[:150]}")
        A[p] = a
    return A, reviewed


def review_rows(batch: pd.DataFrame, ids, problem: str) -> tuple[set, list]:
    """LLM confirmation of specific candidate rows (used by the hybrid pipeline)."""
    cols = [c for c in (RELEVANT.get(problem) or list(batch.columns)) if c in batch.columns]
    ids = sorted(int(i) for i in ids)
    confirmed, msgs = set(), []
    for i in range(0, len(ids), CHUNK):
        chunk = ids[i:i + CHUNK]
        rows = [{"_id": j, **batch.loc[j, cols].to_dict()} for j in chunk]
        r = llm.call(_rows_prompt(problem, rows))
        d = r.data if isinstance(r.data, dict) else {}
        for f in d.get("flagged", []) or []:
            try:
                fid = int(f.get("id") if isinstance(f, dict) else f)
            except (TypeError, ValueError):
                continue
            if fid in chunk:
                confirmed.add(fid)
                if len(msgs) < 3 and isinstance(f, dict):
                    msgs.append(f"row {fid}: {str(f.get('reason', ''))[:150]}")
    return confirmed, msgs
