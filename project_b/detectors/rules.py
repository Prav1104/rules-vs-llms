"""Family (a): declarative rules / schema checks. Cheap, deterministic, explainable."""
from __future__ import annotations

import re

import pandas as pd

from project_b.detectors.base import Alert

ISO_RE = r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}$"
LAT_BOX, LON_BOX = (40.45, 40.95), (-74.30, -73.65)
PREFIX_BOROUGH = {"100": "MANHATTAN", "101": "MANHATTAN", "102": "MANHATTAN", "103": "STATEN ISLAND",
                  "104": "BRONX", "112": "BROOKLYN", "110": "QUEENS", "111": "QUEENS", "113": "QUEENS",
                  "114": "QUEENS", "116": "QUEENS"}
PHONE = r"(?:\(\d{3}\)\s*|\b\d{3}[-.\s])\d{3}[-.\s]\d{4}\b"
EMAIL = r"[\w.+-]+@[\w-]+\.[\w.]+"
NAME_CUE = r"(?i:\bmy name is\b|\bcontact (?:mr|mrs|ms)\.?\b)|\b(?:Mr|Mrs|Ms|Dr)\.?\s+[A-Z][a-z]+"
PII_RE = re.compile(f"{PHONE}|{EMAIL}|{NAME_CUE}")
CLOSED_WORDS = re.compile(r"\b(?:took action|responded|were gone|inspected|violations? (?:was|were) issued|cleaned|"
                          r"repaired|no violation|resolved|not able to gain access|shut|determined|"
                          r"provided additional information|completed|has been closed|was closed|fixed)\b", re.I)
OPEN_WORDS = re.compile(r"\b(?:will (?:contact|inspect|be)|still open|in progress|has been assigned|is assigned|"
                        r"pending|scheduled|remains open|has been received|awaiting)\b", re.I)
OPEN_STATUSES = {"Open", "In Progress", "Assigned", "Pending", "Started", "Unspecified"}
TEXT_COLS = ["descriptor", "resolution_description", "incident_address"]
NULL_SPIKE_COLS = ["descriptor", "incident_zip", "incident_address", "resolution_description", "latitude",
                   "longitude", "city"]


# ---------- masks (also used by profiling and cleaning) ----------
def _dt(s):
    return pd.to_datetime(s, errors="coerce", format="mixed")


def durations_s(df):
    return (_dt(df["closed_date"]) - _dt(df["created_date"])).dt.total_seconds()


def closed_before_created_mask(df):
    return (durations_s(df) < 0).fillna(False)


def latlon_out_of_box_mask(df):
    lat = pd.to_numeric(df["latitude"], errors="coerce")
    lon = pd.to_numeric(df["longitude"], errors="coerce")
    ok = lat.between(*LAT_BOX) & lon.between(*LON_BOX)
    return (~ok) & lat.notna() & lon.notna()


def zip_borough(z):
    return PREFIX_BOROUGH.get(str(z)[:3]) if isinstance(z, str) and len(z) == 5 else None


def zip_borough_mismatch_mask(df):
    exp = df["incident_zip"].map(zip_borough)
    known = exp.notna() & df["borough"].isin(list(set(PREFIX_BOROUGH.values())))
    return known & (exp != df["borough"])


def pii_mask(df):
    m = pd.Series(False, index=df.index)
    for c in TEXT_COLS:
        m |= df[c].astype(str).str.contains(PII_RE, na=False)
    return m


def resolution_status_contradiction_mask(df):
    t = df["resolution_description"].fillna("").astype(str)
    closed_txt = t.str.contains(CLOSED_WORDS)
    open_txt = t.str.contains(OPEN_WORDS)
    st = df["status"].fillna("")
    return ((st == "Closed") & open_txt & ~closed_txt) | (st.isin(OPEN_STATUSES) & closed_txt & ~open_txt)


def _near_dup_key(df):
    norm = lambda s: s.fillna("").astype(str).str.lower().str.replace(r"[^a-z0-9]", "", regex=True)  # noqa: E731
    return norm(df["complaint_type"]) + "|" + norm(df["descriptor"]) + "|" + df["incident_zip"].fillna("") + "|" + norm(df["incident_address"])


# ---------- detectors ----------
def detect(batch: pd.DataFrame, ref) -> dict[str, Alert]:
    A = {}
    cols = list(batch.columns)

    a = Alert("a_column_renamed_dropped", "rules")
    missing, extra = [c for c in ref.columns if c not in cols], [c for c in cols if c not in ref.columns]
    if missing or extra:
        a.batch_flag = True
        a.messages.append(f"schema mismatch: missing={missing} unexpected={extra}")
    A[a.problem] = a

    b = Alert("b_type_change", "rules")
    for c in cols:
        if c in ref.dtypes and str(batch[c].dtype) != ref.dtypes[c]:
            b.batch_flag = True
            b.messages.append(f"column '{c}' dtype {batch[c].dtype} != expected {ref.dtypes[c]}")
    A[b.problem] = b

    c_ = Alert("c_date_format_switch", "rules")
    for col in ("created_date", "closed_date"):
        if col in cols:
            s = batch[col]
            bad = s.notna() & ~s.astype(str).str.match(ISO_RE)
            if bad.any():
                c_.rows |= set(batch.index[bad])
                c_.messages.append(f"{bad.sum()} values in '{col}' not ISO-8601, e.g. {s[bad].iloc[0]} "
                                   f"(first at row {batch.index[bad][0]})")
    A[c_.problem] = c_

    d = Alert("d_latlon_swap", "rules")
    if {"latitude", "longitude"} <= set(cols):
        m = latlon_out_of_box_mask(batch)
        if m.any():
            d.rows = set(batch.index[m])
            lat = pd.to_numeric(batch["latitude"], errors="coerce")[m]
            swapped = lon_in = lat.between(*LON_BOX)
            d.messages.append(f"{m.sum()} rows outside NYC lat/lon box; {int(swapped.sum())} look swapped "
                              f"(latitude {lat.iloc[0]:.4f} is a NYC longitude)" if lon_in.any() else
                              f"{m.sum()} rows outside NYC lat/lon box")
    A[d.problem] = d

    e = Alert("e_exact_duplicates", "rules")
    m = batch.duplicated(keep="first")
    if m.any():
        e.rows = set(batch.index[m])
        e.messages.append(f"{m.sum()} rows are exact copies of earlier rows (e.g. row {batch.index[m][0]})")
    A[e.problem] = e

    f = Alert("f_near_duplicates", "rules")
    if {"complaint_type", "descriptor", "incident_zip", "incident_address", "created_date", "unique_key"} <= set(cols):
        tmp = pd.DataFrame({"k": _near_dup_key(batch), "t": _dt(batch["created_date"]), "u": batch["unique_key"]})
        tmp = tmp[~batch.duplicated(keep="first")].sort_values(["k", "t"])
        same = (tmp["k"] == tmp["k"].shift()) & (tmp["u"] != tmp["u"].shift()) & \
               ((tmp["t"] - tmp["t"].shift()).dt.total_seconds().abs() <= 300) & (tmp["k"].str.len() > 6)
        if same.any():
            f.rows = set(tmp.index[same])
            f.messages.append(f"{same.sum()} rows repeat complaint+descriptor+zip+address of another request within 5 min")
    A[f.problem] = f

    g = Alert("g_null_spike_agency", "rules")
    if "agency" in cols:
        for ag, grp in batch.groupby("agency"):
            if len(grp) < 20:
                continue
            for col in NULL_SPIKE_COLS:
                if col in cols and grp[col].isna().mean() > 0.6:
                    g.batch_flag = True
                    g.rows |= set(grp.index[grp[col].isna()])
                    g.messages.append(f"agency {ag}: {grp[col].isna().mean():.0%} null in '{col}' (> 60%)")
    A[g.problem] = g

    h = Alert("h_closed_before_created", "rules")
    if {"closed_date", "created_date"} <= set(cols):
        m = closed_before_created_mask(batch)
        if m.any():
            h.rows = set(batch.index[m])
            i0 = batch.index[m][0]
            h.messages.append(f"{m.sum()} rows closed before created, e.g. row {i0}: "
                              f"created {batch.at[i0, 'created_date']} closed {batch.at[i0, 'closed_date']}")
    A[h.problem] = h

    i = Alert("i_zip_borough_mismatch", "rules")
    if {"incident_zip", "borough"} <= set(cols):
        m = zip_borough_mismatch_mask(batch)
        if m.any():
            i.rows = set(batch.index[m])
            i0 = batch.index[m][0]
            i.messages.append(f"{m.sum()} rows: ZIP prefix contradicts borough, e.g. ZIP {batch.at[i0, 'incident_zip']} "
                              f"is {zip_borough(batch.at[i0, 'incident_zip'])} but borough={batch.at[i0, 'borough']}")
    A[i.problem] = i

    j = Alert("j_complaint_descriptor_mismatch", "rules")
    if {"complaint_type", "descriptor"} <= set(cols):
        known = batch["complaint_type"].isin(list(ref.pair_counts))
        pairs = list(zip(batch["complaint_type"], batch["descriptor"]))
        m = pd.Series([p not in ref.allowed_pairs for p in pairs], index=batch.index) & known & batch["descriptor"].notna()
        if m.any():
            j.rows = set(batch.index[m])
            i0 = batch.index[m][0]
            j.messages.append(f"{m.sum()} rows with descriptor not on the allow-list for the complaint type, e.g. "
                              f"{batch.at[i0, 'complaint_type']} + {batch.at[i0, 'descriptor']}")
    A[j.problem] = j

    k = Alert("k_resolution_status_contradiction", "rules")
    if {"status", "resolution_description"} <= set(cols):
        m = resolution_status_contradiction_mask(batch)
        if m.any():
            k.rows = set(batch.index[m])
            i0 = batch.index[m][0]
            k.messages.append(f"{m.sum()} rows: status {batch.at[i0, 'status']} but text says "
                              f"{str(batch.at[i0, 'resolution_description'])[:80]}")
    A[k.problem] = k

    l_ = Alert("l_pii_in_text", "rules")
    if set(TEXT_COLS) <= set(cols):
        m = pii_mask(batch)
        if m.any():
            l_.rows = set(batch.index[m])
            l_.messages.append(f"{m.sum()} rows with phone/email/name pattern in free text (values masked)")
    A[l_.problem] = l_
    return A
