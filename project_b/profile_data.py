"""Task 1 - profile real quality problems already present in the raw data.

    python -m project_b.profile_data [--nrows 1000000]

Writes project_b/results/profile.md with counts, % and examples.
"""
from __future__ import annotations

import argparse
from pathlib import Path

import pandas as pd

from project_b.data_io import COLUMNS, is_real, load
from project_b.detectors import rules as R

RES = Path(__file__).resolve().parent / "results"


def run(df: pd.DataFrame) -> str:
    n = len(df)
    out = [f"# Data profile - {df.attrs.get('source')} ({n:,} rows)", ""]
    if not is_real(df):
        out += ["> **WARNING: synthetic stand-in data. Re-run after `python -m project_b.download` for real findings.**", ""]

    checks = []

    def add(name, mask, cols, note=""):
        mask = mask.fillna(False) if hasattr(mask, "fillna") else mask
        k = int(mask.sum())
        ex = df.loc[mask, cols].head(3).to_dict(orient="records") if k else []
        checks.append((name, k, note, ex))

    created, closed = R._dt(df["created_date"]), R._dt(df["closed_date"])
    add("Closed date earlier than created date", R.closed_before_created_mask(df), ["unique_key", "created_date", "closed_date", "agency"])
    add("Closed date in the far past (< 2000) or future (> 2025)", (closed.dt.year < 2000) | (closed.dt.year > 2025), ["unique_key", "closed_date"])
    add("Created and closed at the exact same second", (closed == created), ["unique_key", "created_date", "closed_date", "agency"],
        "often auto-closed or placeholder")
    add("Status Closed but no closed date", (df["status"] == "Closed") & df["closed_date"].isna(), ["unique_key", "status", "closed_date"])
    add("Open-type status but has a closed date", df["status"].isin(R.OPEN_STATUSES) & df["closed_date"].notna(), ["unique_key", "status", "closed_date"])
    add("Lat/lon present but outside NYC bounding box", R.latlon_out_of_box_mask(df), ["unique_key", "latitude", "longitude", "borough"])
    add("Lat/lon missing", df["latitude"].isna() | df["longitude"].isna(), ["unique_key", "incident_address", "borough"])
    add("ZIP missing or not 5 digits", df["incident_zip"].isna(), ["unique_key", "incident_address", "borough"])
    add("ZIP prefix contradicts borough", R.zip_borough_mismatch_mask(df), ["unique_key", "incident_zip", "borough", "city"])
    add("Borough 'Unspecified' or missing", df["borough"].isin(["Unspecified"]) | df["borough"].isna(), ["unique_key", "incident_zip", "borough"])
    add("Duplicate unique_key", df["unique_key"].duplicated(keep=False), ["unique_key", "created_date", "complaint_type"])
    add("Exact duplicate rows", df.duplicated(keep="first"), ["unique_key", "created_date", "complaint_type"])
    key = R._near_dup_key(df)
    tmp = pd.DataFrame({"k": key, "t": created}).sort_values(["k", "t"])
    nd = (tmp["k"] == tmp["k"].shift()) & ((tmp["t"] - tmp["t"].shift()).dt.total_seconds() <= 300) & (tmp["k"].str.len() > 6)
    add("Near-duplicate requests (same type+descriptor+ZIP+address within 5 min)", nd.reindex(df.index).fillna(False),
        ["unique_key", "created_date", "complaint_type", "incident_address"], "many are genuine repeat callers - not all are errors")
    ct_lower = df["complaint_type"].str.lower().str.strip()
    variants = df.groupby(ct_lower)["complaint_type"].nunique()
    add("Complaint type with inconsistent casing/spelling variants", ct_lower.isin(variants[variants > 1].index),
        ["complaint_type"], f"{int((variants > 1).sum())} complaint types have >1 spelling")
    add("Resolution text contradicts status (keyword rule)", R.resolution_status_contradiction_mask(df),
        ["unique_key", "status", "resolution_description"])
    add("Phone/email/name pattern in free text", R.pii_mask(df), ["unique_key"], "examples withheld (PII)")
    add("Descriptor missing", df["descriptor"].isna(), ["unique_key", "complaint_type"])

    out += ["| Check | Rows | % | Note |", "|---|---|---|---|"]
    for name, k, note, _ in checks:
        out.append(f"| {name} | {k:,} | {100 * k / max(n, 1):.3f}% | {note} |")
    out += ["", "## Null rate per column", "", "| Column | Null % |", "|---|---|"]
    for c in COLUMNS:
        out.append(f"| {c} | {100 * df[c].isna().mean():.2f}% |")
    out += ["", "## Examples", ""]
    for name, k, note, ex in checks:
        if ex and "PII" not in note:
            out.append(f"**{name}**")
            for e in ex:
                out.append(f"- `{e}`")
            out.append("")
    out += ["## Status values", "", "\n".join(f"- {k}: {v:,}" for k, v in df["status"].value_counts(dropna=False).head(15).items())]
    return "\n".join(out)


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--nrows", type=int, default=None)
    a = ap.parse_args()
    df = load(nrows=a.nrows)
    RES.mkdir(exist_ok=True)
    md = run(df)
    (RES / "profile.md").write_text(md)
    print(md[:3000])
