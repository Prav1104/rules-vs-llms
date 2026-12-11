"""Corruption injector - 12 problem types at a controlled rate (Task 2).

    from project_b.injector import inject
    bad, truth = inject(clean_batch, "d_latlon_swap", rate=0.02, seed=1)

`truth` = {"problem", "batch_level": bool, "rows": set(row positions in `bad`), "detail": str}
CLI demo:  python -m project_b.injector --problem i_zip_borough_mismatch --rate 0.05
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from project_b.detectors.base import BATCH_LEVEL, PROBLEMS
from project_b.detectors.rules import PREFIX_BOROUGH

ALT_FMT = "%m/%d/%Y %I:%M:%S %p"
FIRST = ["James", "Maria", "Wei", "Priya", "Carlos", "Aisha", "John", "Fatima", "David", "Sofia"]
LAST = ["Rodriguez", "Smith", "Chen", "Patel", "Johnson", "Khan", "Williams", "Garcia", "Kim", "Brown"]
ZIP_BY_BOROUGH = {}
for p, b in PREFIX_BOROUGH.items():
    ZIP_BY_BOROUGH.setdefault(b, []).append(p)


def _pick(rng, n, rate, mask=None):
    cand = np.arange(n) if mask is None else np.flatnonzero(np.asarray(mask))
    k = max(1, int(round(rate * n)))
    return np.sort(rng.choice(cand, size=min(k, len(cand)), replace=False)) if len(cand) else np.array([], int)


def _typo(s: str, rng) -> str:
    if not isinstance(s, str) or len(s) < 4:
        return s
    i = int(rng.integers(1, len(s) - 1))
    ops = [lambda: s[:i] + s[i + 1:], lambda: s[:i] + s[i] + s[i:], lambda: s.lower(), lambda: s.replace(" ", "  ", 1)]
    return ops[int(rng.integers(0, len(ops)))]()


def inject(df: pd.DataFrame, problem: str, rate: float = 0.02, seed: int = 0, ref=None):
    rng = np.random.default_rng(seed)
    b = df.copy().reset_index(drop=True)
    n = len(b)
    rows: set = set()
    detail = ""

    if problem == "a_column_renamed_dropped":
        col = rng.choice(["incident_zip", "borough", "descriptor", "status", "closed_date"])
        if rng.random() < 0.5:
            new = {"incident_zip": "zip_code", "borough": "boro", "descriptor": "complaint_detail",
                   "status": "request_status", "closed_date": "date_closed"}[col]
            b = b.rename(columns={col: new})
            detail = f"renamed {col} -> {new}"
        else:
            b = b.drop(columns=[col])
            detail = f"dropped {col}"

    elif problem == "b_type_change":
        col = rng.choice(["latitude", "longitude"])
        b[col] = b[col].map(lambda v: None if pd.isna(v) else f"{v}")
        detail = f"{col} sent as strings"

    elif problem == "c_date_format_switch":
        start = int(rng.integers(int(0.3 * n), int(0.7 * n)))
        for col in ("created_date", "closed_date"):
            seg = pd.to_datetime(b.loc[start:, col], errors="coerce")
            b.loc[start:, col] = seg.dt.strftime(ALT_FMT).where(seg.notna(), None)
        rows = set(range(start, n))
        detail = f"dates switch to {ALT_FMT!r} from row {start}"

    elif problem == "d_latlon_swap":
        idx = _pick(rng, n, rate, b["latitude"].notna() & b["longitude"].notna())
        b.loc[idx, ["latitude", "longitude"]] = b.loc[idx, ["longitude", "latitude"]].to_numpy()
        rows = set(idx)

    elif problem == "e_exact_duplicates":
        idx = _pick(rng, n, rate)
        b = pd.concat([b, b.loc[idx]], ignore_index=True)
        rows = set(range(n, n + len(idx)))

    elif problem == "f_near_duplicates":
        idx = _pick(rng, n, rate, b["created_date"].notna())
        dup = b.loc[idx].copy()
        shift = pd.to_timedelta(rng.integers(1, 240, len(idx)), unit="s")
        dup["created_date"] = (pd.to_datetime(dup["created_date"]) + shift).dt.strftime("%Y-%m-%dT%H:%M:%S").to_numpy()
        dup["unique_key"] = [str(90000000 + int(rng.integers(0, 9999999))) for _ in idx]
        col = rng.choice(["descriptor", "incident_address"], size=len(idx))
        for r, c in zip(dup.index, col):
            dup.at[r, c] = _typo(dup.at[r, c], rng)
        b = pd.concat([b, dup], ignore_index=True)
        rows = set(range(n, n + len(idx)))

    elif problem == "g_null_spike_agency":
        ag = b["agency"].value_counts()
        ag = ag[ag >= 20].index
        agency = rng.choice(list(ag)) if len(ag) else b["agency"].iloc[0]
        m = (b["agency"] == agency).to_numpy()
        idx = _pick(rng, n, 0.7 * m.mean(), m)
        cols = list(rng.choice(["descriptor", "incident_zip", "incident_address", "resolution_description",
                                "latitude", "longitude"], size=2, replace=False))
        b.loc[idx, cols] = None
        rows = set(idx)
        detail = f"agency {agency}: 70% nulls in {cols}"

    elif problem == "h_closed_before_created":
        idx = _pick(rng, n, rate, b["created_date"].notna())
        back = pd.to_timedelta(rng.integers(3600, 30 * 86400, len(idx)), unit="s")
        b.loc[idx, "closed_date"] = (pd.to_datetime(b.loc[idx, "created_date"]) - back).dt.strftime("%Y-%m-%dT%H:%M:%S").to_numpy()
        rows = set(idx)

    elif problem == "i_zip_borough_mismatch":
        idx = _pick(rng, n, rate, b["borough"].isin(list(ZIP_BY_BOROUGH)) & b["incident_zip"].notna())
        zips_by_b = {}
        for z in b["incident_zip"].dropna().unique():
            zb = PREFIX_BOROUGH.get(z[:3])
            if zb:
                zips_by_b.setdefault(zb, []).append(z)
        for r in idx:
            others = [z for bo, zs in zips_by_b.items() if bo != b.at[r, "borough"] for z in zs]
            if others:
                b.at[r, "incident_zip"] = rng.choice(others)
                rows.add(int(r))

    elif problem == "j_complaint_descriptor_mismatch":
        idx = _pick(rng, n, rate, b["complaint_type"].notna() & b["descriptor"].notna())
        by_ct = b.groupby("complaint_type")["descriptor"].agg(lambda s: set(s.dropna()))
        for r in idx:
            own = by_ct.get(b.at[r, "complaint_type"], set())
            foreign = [d for ct, ds in by_ct.items() if ct != b.at[r, "complaint_type"] for d in ds if d not in own]
            if foreign:
                b.at[r, "descriptor"] = rng.choice(foreign)
                rows.add(int(r))

    elif problem == "k_resolution_status_contradiction":
        idx = _pick(rng, n, rate, b["resolution_description"].notna() & b["status"].notna())
        for r in idx:
            b.at[r, "status"] = rng.choice(["Open", "In Progress"]) if b.at[r, "status"] == "Closed" else "Closed"
            rows.add(int(r))
        detail = "status flipped, resolution text kept"

    elif problem == "l_pii_in_text":
        idx = _pick(rng, n, rate)
        for r in idx:
            fn, ln = rng.choice(FIRST), rng.choice(LAST)
            kind = rng.integers(0, 3)
            if kind == 0:
                pii = f"Caller {fn} {ln} can be reached at ({rng.integers(200, 999)}) {rng.integers(200, 999)}-{rng.integers(1000, 9999)}."
            elif kind == 1:
                pii = f"Contact {fn.lower()}.{ln.lower()}{rng.integers(1, 99)}@gmail.com for access."
            else:
                pii = f"Tenant {fn} {ln} reported the issue again."
            col = "resolution_description" if rng.random() < 0.8 else "descriptor"
            b.at[r, col] = f"{b.at[r, col] or ''} {pii}".strip()
            rows.add(int(r))
    else:
        raise ValueError(problem)

    return b, {"problem": problem, "batch_level": problem in BATCH_LEVEL or problem == "c_date_format_switch",
               "rows": rows, "detail": detail}


if __name__ == "__main__":
    from project_b.data_io import batches, load
    ap = argparse.ArgumentParser()
    ap.add_argument("--problem", choices=list(PROBLEMS), default="d_latlon_swap")
    ap.add_argument("--rate", type=float, default=0.02)
    a = ap.parse_args()
    b0 = next(batches(load(nrows=50000), 1000, 1))
    bad, t = inject(b0, a.problem, a.rate)
    print(a.problem, "|", t["detail"], "| corrupted rows:", len(t["rows"]))
    print(bad.loc[sorted(t["rows"])[:3]] if t["rows"] else bad.head(3))
