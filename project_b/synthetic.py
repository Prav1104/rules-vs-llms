"""OFFLINE stand-in for NYC 311 so the whole Project B pipeline runs without internet.

    python -m project_b.synthetic --rows 200000

It mimics the 311 schema, the main complaint types/descriptors, ZIP-borough
geography, statuses and resolution wording, plus a few *natural* quality
problems at low rates. Numbers measured on it are for development only -
RESULTS_B.md must report numbers on the real 2023 download.
"""
from __future__ import annotations

import argparse

import numpy as np
import pandas as pd

from project_b.data_io import SYN_CSV

COMPLAINTS = {
    ("NYPD", "New York City Police Department"): {
        "Noise - Residential": ["Loud Music/Party", "Banging/Pounding", "Loud Talking", "Loud Television"],
        "Noise - Street/Sidewalk": ["Loud Music/Party", "Loud Talking"],
        "Illegal Parking": ["Blocked Hydrant", "Double Parked Blocking Traffic", "Posted Parking Sign Violation", "Blocked Sidewalk"],
        "Blocked Driveway": ["No Access", "Partial Access"],
        "Abandoned Vehicle": ["With License Plate", "Without License Plate"],
    },
    ("HPD", "Department of Housing Preservation and Development"): {
        "HEAT/HOT WATER": ["ENTIRE BUILDING", "APARTMENT ONLY"],
        "PLUMBING": ["WATER SUPPLY", "TOILET", "BATHTUB/SHOWER", "LEAKY FAUCET"],
        "PAINT/PLASTER": ["WALL", "CEILING"],
        "UNSANITARY CONDITION": ["PESTS", "MOLD", "GARBAGE/RECYCLING STORAGE"],
    },
    ("DSNY", "Department of Sanitation"): {
        "Dirty Condition": ["Trash", "Litter", "Graffiti"],
        "Missed Collection": ["Trash", "Recycling - Paper", "Recycling - Metal/Glass/Plastic"],
    },
    ("DOT", "Department of Transportation"): {
        "Street Condition": ["Pothole", "Cave-in", "Defective Hardware"],
        "Street Light Condition": ["Street Light Out", "Street Light Cycling"],
    },
    ("DEP", "Department of Environmental Protection"): {
        "Water System": ["Hydrant Leaking (WC1)", "No Water (WNW)", "Leak (Use Comments) (WA2)"],
        "Noise": ["Noise: Construction Before/After Hours (NM1)", "Noise: Alarms (NR3)"],
    },
}
ZIPS = {
    "MANHATTAN": ["10001", "10002", "10003", "10009", "10011", "10016", "10025", "10027", "10031", "10032", "10034", "10128"],
    "BRONX": ["10451", "10452", "10453", "10456", "10457", "10458", "10462", "10467", "10468"],
    "BROOKLYN": ["11201", "11203", "11206", "11207", "11211", "11212", "11215", "11221", "11226", "11233"],
    "QUEENS": ["11101", "11354", "11355", "11368", "11372", "11373", "11375", "11385", "11432", "11691"],
    "STATEN ISLAND": ["10301", "10304", "10305", "10306", "10312", "10314"],
}
CENTER = {"MANHATTAN": (40.78, -73.97), "BRONX": (40.84, -73.88), "BROOKLYN": (40.65, -73.95),
          "QUEENS": (40.72, -73.82), "STATEN ISLAND": (40.58, -74.15)}
CLOSED_RES = [
    "The Police Department responded to the complaint and took action to fix the condition.",
    "The Police Department responded and upon arrival those responsible for the condition were gone.",
    "The Police Department reviewed your complaint and provided additional information below.",
    "The Department of Housing Preservation and Development inspected the following conditions. Violations were issued.",
    "The Department of Sanitation cleaned the location.",
    "The Department of Transportation inspected the condition and repaired the problem.",
    "The Department of Environmental Protection investigated this complaint and shut the running hydrant.",
    "The Department of Housing Preservation and Development was not able to gain access to inspect the conditions.",
]
OPEN_RES = [
    "The Department of Housing Preservation and Development will contact the property owner. This complaint is still open.",
    "Your request has been assigned to a crew and is in progress.",
    "The Department of Transportation has scheduled an inspection. The complaint remains open.",
    "This complaint has been received and is pending review by the agency.",
]
STREETS = ["BROADWAY", "AMSTERDAM AVENUE", "FLATBUSH AVENUE", "GRAND CONCOURSE", "QUEENS BOULEVARD",
           "VICTORY BOULEVARD", "ATLANTIC AVENUE", "JAMAICA AVENUE", "WEST 181 STREET", "EAST 14 STREET"]


def generate(n: int, seed: int = 0) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    agencies = list(COMPLAINTS)
    a_idx = rng.choice(len(agencies), n, p=[0.4, 0.25, 0.15, 0.1, 0.1])
    rows = []
    start = np.datetime64("2023-01-01T00:00:00")
    created = start + rng.integers(0, 365 * 86400, n).astype("timedelta64[s]")
    for i in range(n):
        (ag, ag_name) = agencies[a_idx[i]]
        ct = rng.choice(list(COMPLAINTS[(ag, ag_name)]))
        desc = rng.choice(COMPLAINTS[(ag, ag_name)][ct])
        boro = rng.choice(list(ZIPS), p=[0.22, 0.2, 0.3, 0.23, 0.05])
        lat, lon = CENTER[boro]
        closed_p = 0.93
        status = "Closed" if rng.random() < closed_p else rng.choice(["Open", "In Progress", "Assigned"])
        cd = created[i]
        close = cd + np.timedelta64(int(rng.exponential(2 * 86400)) + 60, "s") if status == "Closed" else None
        res = rng.choice(CLOSED_RES) if status == "Closed" else rng.choice(OPEN_RES)
        rows.append({
            "unique_key": str(56000000 + i), "created_date": str(cd), "closed_date": None if close is None else str(close),
            "agency": ag, "agency_name": ag_name, "complaint_type": ct, "descriptor": desc,
            "location_type": rng.choice(["RESIDENTIAL BUILDING", "Street/Sidewalk", "Store/Commercial"]),
            "incident_zip": rng.choice(ZIPS[boro]),
            "incident_address": f"{rng.integers(1, 2500)} {rng.choice(STREETS)}",
            "city": "NEW YORK" if boro == "MANHATTAN" else boro.title(),
            "status": status, "resolution_description": res, "borough": boro,
            "latitude": round(lat + rng.normal(0, 0.03), 8), "longitude": round(lon + rng.normal(0, 0.03), 8),
        })
    df = pd.DataFrame(rows)
    # natural quality problems at low rates (so profiling has something to find)
    m = rng.random(n) < 0.004
    df.loc[m & df.closed_date.notna(), "closed_date"] = "1900-01-01T00:00:00"
    df.loc[rng.random(n) < 0.02, ["latitude", "longitude"]] = np.nan
    df.loc[rng.random(n) < 0.01, "incident_zip"] = None
    df.loc[rng.random(n) < 0.003, "borough"] = "Unspecified"
    return df


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--rows", type=int, default=200000)
    a = ap.parse_args()
    SYN_CSV.parent.mkdir(exist_ok=True)
    generate(a.rows).to_csv(SYN_CSV, index=False)
    print(f"wrote {a.rows:,} synthetic rows to {SYN_CSV}")
