"""Compare hand-entered official-calculator results with our expected values.

Fill official_old / official_new in official_checks.csv from the Income Tax
Department's calculator, then:  python -m project_a.tests.check_official
"""
import csv
from pathlib import Path

p = Path(__file__).resolve().parent / "official_checks.csv"
rows = list(csv.DictReader(p.open()))
done = [r for r in rows if r["official_old"] and r["official_new"]]
bad = [r for r in done if abs(float(r["official_old"]) - float(r["expected_old"])) > 0.5
       or abs(float(r["official_new"]) - float(r["expected_new"])) > 0.5]
print(f"{len(done)}/{len(rows)} checked against the official calculator, {len(bad)} mismatches")
for r in bad:
    print(f"  {r['case_id']} ({r['tag']}): expected old/new {r['expected_old']}/{r['expected_new']}, "
          f"official {r['official_old']}/{r['official_new']}")
