"""ONLINE STEP - download NYC 311 Service Requests created in 2023.

    python -m project_b.download                 # full year (~3M rows, a few GB, slow)
    python -m project_b.download --limit 500000  # a sample (rows ordered by created_date
                                                 # unless --random-days is used)
    python -m project_b.download --random-days 60 --per-day 5000   # spread sample (recommended)

Source: NYC Open Data, dataset erm2-nwe9 ("311 Service Requests from 2010 to
Present") via the Socrata SODA API. Optional: set SOCRATA_APP_TOKEN in .env for
higher rate limits. Output: project_b/data/nyc311_2023.csv
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import io
import os
import random
import time
import urllib.parse
import urllib.request

from project_b.data_io import COLUMNS, RAW_CSV

API = "https://data.cityofnewyork.us/resource/erm2-nwe9.csv"
PAGE = 50000


def fetch(where: str, limit: int, offset: int) -> list[dict]:
    q = {"$select": ",".join(COLUMNS), "$where": where, "$order": "unique_key",
         "$limit": limit, "$offset": offset}
    url = API + "?" + urllib.parse.urlencode(q)
    req = urllib.request.Request(url)
    tok = os.environ.get("SOCRATA_APP_TOKEN")
    if tok:
        req.add_header("X-App-Token", tok)
    for attempt in range(5):
        try:
            with urllib.request.urlopen(req, timeout=300) as r:
                return list(csv.DictReader(io.StringIO(r.read().decode("utf-8"))))
        except Exception as e:  # noqa: BLE001
            print("  retry", attempt + 1, e)
            time.sleep(5 * (attempt + 1))
    raise RuntimeError("download failed")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--random-days", type=int, default=None)
    ap.add_argument("--per-day", type=int, default=5000)
    a = ap.parse_args()
    RAW_CSV.parent.mkdir(exist_ok=True)
    year = "created_date between '2023-01-01T00:00:00' and '2023-12-31T23:59:59'"
    if a.random_days:
        days = sorted(random.Random(0).sample(range(365), a.random_days))
        wheres = []
        for d in days:
            day = dt.date(2023, 1, 1) + dt.timedelta(days=d)
            wheres.append((f"created_date between '{day}T00:00:00' and '{day}T23:59:59'", a.per_day))
    else:
        wheres = [(year, a.limit)]
    n = 0
    with RAW_CSV.open("w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=COLUMNS)
        w.writeheader()
        for where, cap in wheres:
            off = 0
            while cap is None or off < cap:
                rows = fetch(where, PAGE if cap is None else min(PAGE, cap - off), off)
                if not rows:
                    break
                w.writerows(rows)
                off += len(rows)
                n += len(rows)
                print(f"{n:,} rows", end="\r")
                if len(rows) < PAGE:
                    break
    print(f"\nwrote {n:,} rows to {RAW_CSV}")


if __name__ == "__main__":
    main()
