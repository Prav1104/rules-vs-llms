"""Reference profile learned from clean data (used by rules + stats detectors)
and the cleaning step that produces "clean" batches for false-alarm measurement.

NOTE ON BIAS: `clean()` removes rows that our own rule checks flag as already
broken in the raw data. That makes false-alarm rates of *rule* detectors on
"clean" batches optimistic for those exact checks. RESULTS_B.md should say so,
and also report alert rates on raw (uncleaned) batches.
"""
from __future__ import annotations

import pickle
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
import pandas as pd

from project_b.data_io import COLUMNS
from project_b.detectors import rules as R

HERE = Path(__file__).resolve().parent


@dataclass
class Reference:
    columns: list
    dtypes: dict
    zip_borough: dict = field(default_factory=dict)        # zip -> Counter(borough)
    pair_counts: dict = field(default_factory=dict)        # complaint -> Counter(descriptor)
    allowed_pairs: set = field(default_factory=set)
    agency_null: dict = field(default_factory=dict)        # (agency, col) -> null rate
    null_cols: list = field(default_factory=list)
    duration_q: dict = field(default_factory=dict)         # quantiles of closed-created seconds
    lat_mu: float = 0.0
    lat_sd: float = 1.0
    lon_mu: float = 0.0
    lon_sd: float = 1.0
    vocab: set = field(default_factory=set)                # lower-case tokens seen in free text
    cap_vocab: Counter = field(default_factory=Counter)    # capitalised tokens and their counts
    status_model: object = None                            # sklearn pipeline (stats detector k)
    value_shapes: dict = field(default_factory=dict)       # column -> Counter(value shape)


def clean(df: pd.DataFrame) -> pd.DataFrame:
    bad = (R.closed_before_created_mask(df) | R.latlon_out_of_box_mask(df) |
           R.zip_borough_mismatch_mask(df) | df.duplicated(keep="first") |
           R.pii_mask(df) | R.resolution_status_contradiction_mask(df) |
           df["borough"].isin(["Unspecified", None]) | df["borough"].isna())
    return df[~bad].reset_index(drop=True)


def build(df_clean: pd.DataFrame, fit_status_model: bool = True) -> Reference:
    ref = Reference(columns=list(df_clean.columns), dtypes={c: str(t) for c, t in df_clean.dtypes.items()})
    zb = defaultdict(Counter)
    for z, b in zip(df_clean["incident_zip"], df_clean["borough"]):
        if isinstance(z, str) and isinstance(b, str):
            zb[z][b] += 1
    ref.zip_borough = dict(zb)
    pc = defaultdict(Counter)
    for c, d in zip(df_clean["complaint_type"], df_clean["descriptor"]):
        if isinstance(c, str) and isinstance(d, str):
            pc[c][d] += 1
    ref.pair_counts = dict(pc)
    ref.allowed_pairs = {(c, d) for c, cnt in pc.items() for d, k in cnt.items() if k >= 3}
    ref.null_cols = [c for c in COLUMNS if c not in ("unique_key", "agency", "agency_name", "created_date")]
    g = df_clean.groupby("agency")
    for col in ref.null_cols:
        rates = g[col].apply(lambda s: s.isna().mean())
        for ag, r in rates.items():
            ref.agency_null[(ag, col)] = float(r)
    dur = R.durations_s(df_clean).dropna()
    if len(dur):
        ref.duration_q = {q: float(np.quantile(dur, q)) for q in (0.0005, 0.001, 0.5, 0.999)}
    lat, lon = df_clean["latitude"].dropna(), df_clean["longitude"].dropna()
    ref.lat_mu, ref.lat_sd = float(lat.median()), float((lat.quantile(0.75) - lat.quantile(0.25)) / 1.349 or 0.05)
    ref.lon_mu, ref.lon_sd = float(lon.median()), float((lon.quantile(0.75) - lon.quantile(0.25)) / 1.349 or 0.05)
    text = pd.concat([df_clean["resolution_description"].dropna().astype(str).head(200000),
                      df_clean["descriptor"].dropna().astype(str).head(200000)])
    for t in text:
        for tok in t.split():
            w = tok.strip(".,;:()\"'")
            ref.vocab.add(w.lower())
            if w[:1].isupper():
                ref.cap_vocab[w] += 1
    for c in ref.columns:
        ref.value_shapes[c] = Counter(_shape(v) for v in df_clean[c].head(20000))
    if fit_status_model:
        from project_b.detectors import stats
        ref.status_model = stats.fit_status_model(df_clean)
    return ref


def _shape(v) -> str:
    if v is None or (isinstance(v, float) and np.isnan(v)):
        return "NULL"
    s = str(v)
    out = []
    for ch in s[:24]:
        out.append("9" if ch.isdigit() else "a" if ch.isalpha() else ch)
    return "".join(out)


def save(ref: Reference, path: Path) -> None:
    path.write_bytes(pickle.dumps(ref))


def load(path: Path) -> Reference:
    return pickle.loads(path.read_bytes())
