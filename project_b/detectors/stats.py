"""Family (b): statistical / ML detectors, learned from the clean reference profile."""
from __future__ import annotations

import math
from collections import Counter

import numpy as np
import pandas as pd

from project_b.detectors import rules as R
from project_b.detectors.base import Alert


def _shape(v):
    from project_b.reference import _shape as s
    return s(v)


def fit_status_model(df):
    """TF-IDF + logistic regression: P(status is Closed | resolution text)."""
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    d = df[df["resolution_description"].notna() & df["status"].notna()]
    d = d.sample(min(len(d), 200000), random_state=0)
    y = (d["status"] == "Closed").astype(int)
    if y.nunique() < 2:
        return None
    m = make_pipeline(TfidfVectorizer(ngram_range=(1, 2), min_df=3, max_features=50000),
                      LogisticRegression(max_iter=500, class_weight="balanced"))
    m.fit(d["resolution_description"].astype(str), y)
    return m


def detect(batch: pd.DataFrame, ref) -> dict[str, Alert]:
    A = {}
    cols = list(batch.columns)

    # a) renamed/dropped: match unknown columns to missing ones by value-shape distribution
    a = Alert("a_column_renamed_dropped", "stats")
    missing, extra = [c for c in ref.columns if c not in cols], [c for c in cols if c not in ref.columns]
    for e in extra:
        sh = Counter(_shape(v) for v in batch[e].head(2000))
        best, score = None, 0.0
        for m in missing:
            ref_sh = ref.value_shapes.get(m, Counter())
            tot = sum(sh.values()) or 1
            rtot = sum(ref_sh.values()) or 1
            sim = sum(min(sh[k] / tot, ref_sh[k] / rtot) for k in sh)
            if sim > score:
                best, score = m, sim
        a.batch_flag = True
        a.messages.append(f"new column '{e}'" + (f" has the value profile of missing '{best}' (overlap {score:.0%}) -> likely renamed"
                                                 if best and score > 0.5 else " not in reference"))
    for m in missing:
        if not any(m in msg for msg in a.messages):
            a.batch_flag = True
            a.messages.append(f"column '{m}' missing (no column with a matching value profile)")
    A[a.problem] = a

    # b) type change: share of values whose shape differs from the reference shape mix
    b = Alert("b_type_change", "stats")
    for c in cols:
        if c not in ref.dtypes or c in ("unique_key",):
            continue
        s = batch[c]
        if ref.dtypes[c].startswith("float") and not pd.api.types.is_numeric_dtype(s):
            parsed = pd.to_numeric(s, errors="coerce")
            frac = parsed.notna().mean()
            b.batch_flag = True
            b.messages.append(f"'{c}' expected numeric; arrived as text ({frac:.0%} still parse as numbers)")
    A[b.problem] = b

    # c) date format switch: change-point in the per-row value shape sequence
    c_ = Alert("c_date_format_switch", "stats")
    for col in ("created_date", "closed_date"):
        if col not in cols:
            continue
        shapes = batch[col].map(_shape)
        shapes = shapes[shapes != "NULL"]
        if shapes.empty:
            continue
        ref_top = ref.value_shapes.get(col, Counter()).most_common(1)
        dominant = ref_top[0][0] if ref_top else shapes.mode()[0]
        off = shapes != dominant
        if off.mean() > 0.01:
            first = off.idxmax()
            after = off.loc[first:].mean()
            c_.rows |= set(shapes.index[off])
            c_.messages.append(f"'{col}': {off.mean():.0%} of values change shape from {dominant} to "
                               f"{shapes[off].mode()[0]}; switch starts at row {first} ({after:.0%} of rows after it)")
    A[c_.problem] = c_

    # d) lat/lon swap: robust z-score against the reference centre
    d = Alert("d_latlon_swap", "stats")
    if {"latitude", "longitude"} <= set(cols):
        lat = pd.to_numeric(batch["latitude"], errors="coerce")
        lon = pd.to_numeric(batch["longitude"], errors="coerce")
        z = np.maximum(((lat - ref.lat_mu) / ref.lat_sd).abs(), ((lon - ref.lon_mu) / ref.lon_sd).abs())
        zs = np.maximum(((lon - ref.lat_mu) / ref.lat_sd).abs(), ((lat - ref.lon_mu) / ref.lon_sd).abs())
        m = (z > 8) & (zs < 8)
        if m.any():
            d.rows = set(batch.index[m.fillna(False)])
            d.messages.append(f"{int(m.sum())} rows are >8 robust SDs from the NYC centre but fit it when lat/lon are swapped")
    A[d.problem] = d

    # e) exact duplicates: row-hash frequency (same answer as the rule - included for completeness)
    e = Alert("e_exact_duplicates", "stats")
    h = pd.util.hash_pandas_object(batch.astype(str), index=False)
    m = h.duplicated(keep="first")
    if m.any():
        e.rows = set(batch.index[m])
        e.messages.append(f"{m.sum()} rows share a content hash with an earlier row")
    A[e.problem] = e

    # f) near duplicates: char n-gram TF-IDF cosine within (complaint_type, zip) blocks + 10 min window
    f = Alert("f_near_duplicates", "stats")
    need = {"complaint_type", "incident_zip", "descriptor", "incident_address", "created_date", "unique_key"}
    if need <= set(cols):
        from sklearn.feature_extraction.text import TfidfVectorizer
        text = (batch["descriptor"].fillna("") + " " + batch["incident_address"].fillna("")).str.lower()
        t = R._dt(batch["created_date"])
        exact = batch.duplicated(keep="first")
        try:
            X = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 3)).fit_transform(text)
        except ValueError:
            X = None
        if X is not None:
            for _, grp in batch[~exact].groupby([batch["complaint_type"].fillna("").str.lower(), batch["incident_zip"].fillna("")]):
                if len(grp) < 2:
                    continue
                idx = grp.sort_values("created_date").index.to_numpy()
                for p, q in zip(idx[:-1], idx[1:]):
                    dt = abs((t[q] - t[p]).total_seconds()) if pd.notna(t[q]) and pd.notna(t[p]) else 1e9
                    if dt <= 600 and batch.at[p, "unique_key"] != batch.at[q, "unique_key"]:
                        sim = float((X[p] @ X[q].T).toarray()[0, 0])
                        if sim > 0.85:
                            f.rows.add(q)
            if f.rows:
                f.messages.append(f"{len(f.rows)} rows have >85% text similarity to a same-type, same-ZIP request within 10 min")
    A[f.problem] = f

    # g) null spike: binomial z-test of each agency's null rate vs its reference rate
    g = Alert("g_null_spike_agency", "stats")
    if "agency" in cols:
        for ag, grp in batch.groupby("agency"):
            n = len(grp)
            if n < 20:
                continue
            for col in ref.null_cols:
                if col not in cols:
                    continue
                p0 = min(max(ref.agency_null.get((ag, col), 0.05), 0.005), 0.995)
                k = grp[col].isna().sum()
                z = (k - n * p0) / math.sqrt(n * p0 * (1 - p0))
                if z > 6:
                    g.batch_flag = True
                    g.rows |= set(grp.index[grp[col].isna()])
                    g.messages.append(f"agency {ag}: '{col}' null rate {k / n:.0%} vs usual {p0:.0%} (z={z:.1f})")
    A[g.problem] = g

    # h) closed before created: duration below the reference's lowest quantile
    h_ = Alert("h_closed_before_created", "stats")
    if {"closed_date", "created_date"} <= set(cols) and ref.duration_q:
        dur = R.durations_s(batch)
        m = (dur < min(ref.duration_q[0.0005], 0)).fillna(False)
        if m.any():
            h_.rows = set(batch.index[m])
            h_.messages.append(f"{m.sum()} rows have a resolution time below the reference minimum (0.05th pct = "
                               f"{ref.duration_q[0.0005]:.0f}s), e.g. {dur[m].iloc[0] / 3600:.1f} h")
    A[h_.problem] = h_

    # i) ZIP vs borough: empirical P(borough | zip) from reference
    i = Alert("i_zip_borough_mismatch", "stats")
    if {"incident_zip", "borough"} <= set(cols):
        rows = []
        for idx, z, bo in zip(batch.index, batch["incident_zip"], batch["borough"]):
            cnt = ref.zip_borough.get(z)
            if cnt and isinstance(bo, str) and sum(cnt.values()) >= 20:
                if cnt[bo] / sum(cnt.values()) < 0.02:
                    rows.append(idx)
        if rows:
            i.rows = set(rows)
            r0 = rows[0]
            z = batch.at[r0, "incident_zip"]
            i.messages.append(f"{len(rows)} rows where P(borough|ZIP) < 2%, e.g. ZIP {z} is "
                              f"{ref.zip_borough[z].most_common(1)[0][0]} in reference, row says {batch.at[r0, 'borough']}")
    A[i.problem] = i

    # j) complaint vs descriptor: smoothed conditional probability
    j = Alert("j_complaint_descriptor_mismatch", "stats")
    if {"complaint_type", "descriptor"} <= set(cols):
        rows = []
        for idx, c, dsc in zip(batch.index, batch["complaint_type"], batch["descriptor"]):
            cnt = ref.pair_counts.get(c)
            if cnt and isinstance(dsc, str):
                p = (cnt[dsc] + 0.5) / (sum(cnt.values()) + 0.5 * (len(cnt) + 1))
                if p < 0.001:
                    rows.append(idx)
        if rows:
            j.rows = set(rows)
            r0 = rows[0]
            j.messages.append(f"{len(rows)} rows with P(descriptor|complaint) < 0.1%, e.g. "
                              f"{batch.at[r0, 'complaint_type']} + {batch.at[r0, 'descriptor']}")
    A[j.problem] = j

    # k) resolution vs status: text classifier disagrees strongly with the stated status
    k = Alert("k_resolution_status_contradiction", "stats")
    if ref.status_model is not None and {"status", "resolution_description"} <= set(cols):
        has = batch["resolution_description"].notna() & batch["status"].notna()
        if has.any():
            p_closed = ref.status_model.predict_proba(batch.loc[has, "resolution_description"].astype(str))[:, 1]
            st = batch.loc[has, "status"]
            p_stated = np.where(st == "Closed", p_closed, 1 - p_closed)
            m = p_stated < 0.05
            if m.any():
                k.rows = set(st.index[m])
                k.messages.append(f"{int(m.sum())} rows where a text model gives < 5% probability to the stated status")
    A[k.problem] = k

    # l) PII: rare capitalised tokens / digit runs not seen in the reference vocabulary
    l_ = Alert("l_pii_in_text", "stats")
    rows = []
    for col in ("resolution_description", "descriptor"):
        if col not in cols:
            continue
        for idx, t in batch[col].dropna().astype(str).items():
            toks = [w.strip(".,;:()\"'") for w in t.split()]
            unseen_caps = [w for w in toks if w[:1].isupper() and ref.cap_vocab.get(w, 0) == 0 and len(w) > 2 and not w.isupper()]
            digit_runs = sum(ch.isdigit() for ch in t)
            if len(unseen_caps) >= 2 or digit_runs >= 10 or "@" in t:
                rows.append(idx)
    if rows:
        l_.rows = set(rows)
        l_.messages.append(f"{len(rows)} rows contain unseen capitalised words, long digit runs or '@' (possible PII)")
    A[l_.problem] = l_
    return A
