"""Loading, normalising and batching NYC 311 data.

Working schema (16 columns, snake_case). Dates are kept as canonical ISO
strings ("2023-01-31T14:05:00") so that a format switch is observable;
latitude/longitude are float64 so that a type change is observable.
"""
from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd

HERE = Path(__file__).resolve().parent
DATA = HERE / "data"
RAW_CSV = DATA / "nyc311_2023.csv"            # written by download.py (real data)
SYN_CSV = DATA / "synthetic_311.csv"          # written by synthetic.py (offline stand-in)

COLUMNS = ["unique_key", "created_date", "closed_date", "agency", "agency_name", "complaint_type",
           "descriptor", "location_type", "incident_zip", "incident_address", "city", "status",
           "resolution_description", "borough", "latitude", "longitude"]
DATE_COLS = ["created_date", "closed_date"]
ISO = "%Y-%m-%dT%H:%M:%S"
BOROUGHS = ["MANHATTAN", "BRONX", "BROOKLYN", "QUEENS", "STATEN ISLAND"]


def _snake(c: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", c.strip().lower()).strip("_")


def _iso(s: pd.Series) -> pd.Series:
    d = pd.to_datetime(s, errors="coerce", format="mixed")
    return d.dt.strftime(ISO).where(d.notna(), None)


def load(path: Path | None = None, nrows: int | None = None) -> pd.DataFrame:
    """Load real data if downloaded, else the synthetic stand-in."""
    if path is None:
        path = RAW_CSV if RAW_CSV.exists() else SYN_CSV
    if not path.exists():
        raise FileNotFoundError(
            f"{path} not found. Run `python -m project_b.download` (online) "
            f"or `python -m project_b.synthetic` (offline stand-in).")
    df = pd.read_csv(path, dtype=str, nrows=nrows, keep_default_na=False, na_values=[""])
    df.columns = [_snake(c) for c in df.columns]
    missing = [c for c in COLUMNS if c not in df.columns]
    for c in missing:
        df[c] = None
    df = df[COLUMNS].copy()
    for c in DATE_COLS:
        df[c] = _iso(df[c])
    for c in ("latitude", "longitude"):
        df[c] = pd.to_numeric(df[c], errors="coerce")
    df["incident_zip"] = df["incident_zip"].str.extract(r"(\d{5})", expand=False)
    df.attrs["source"] = path.name
    return df


def batches(df: pd.DataFrame, size: int, n: int, seed: int = 0):
    """n random batches (sampled without replacement inside each batch), index reset."""
    rng = np.random.default_rng(seed)
    for _ in range(n):
        idx = rng.choice(len(df), size=min(size, len(df)), replace=False)
        yield df.iloc[np.sort(idx)].reset_index(drop=True)


def is_real(df: pd.DataFrame) -> bool:
    return df.attrs.get("source") == RAW_CSV.name
