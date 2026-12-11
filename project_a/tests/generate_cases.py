"""Generate the Project A test suite (>=200 cases per FY) with expected tax.

    python -m project_a.tests.generate_cases

Writes project_a/tests/cases_fy2024_25.json and cases_fy2025_26.json.
Expected values come from tests/oracle.py (independent implementation).
Cases tagged `official_check` are the ones to verify on the official
Income Tax Department calculator (see official_checks.csv).
"""
import json
import random
from pathlib import Path

from project_a.tests.oracle import tax_new, tax_old

HERE = Path(__file__).resolve().parent


def base(**kw):
    c = dict(age=30, basic_salary=0, hra_received=0, other_salary=0, rent_paid=0, metro=False,
             inv_80c=0, nps_80ccd_1b=0, health_ins_self=0, health_ins_parents=0,
             parents_senior=False, home_loan_interest=0)
    c.update(kw)
    return c


def edge_cases(fy):
    cases = []
    new_sd = 75000
    # thresholds of *taxable* income in the new regime
    new_th = ([300000, 700000, 1000000, 1200000, 1500000] if fy == "2024-25"
              else [400000, 800000, 1200000, 1600000, 2000000, 2400000])
    rebate_lim = 700000 if fy == "2024-25" else 1200000
    for th in new_th + [rebate_lim + 20000, rebate_lim + 40000]:
        for d in (-10, 0, 10, 1000):
            cases.append(("new-slab/rebate edge", base(basic_salary=th + d + new_sd)))
    # old-regime thresholds (salary only, so taxable = gross - 50k)
    for th in (250000, 300000, 500000, 1000000):
        for age in (30, 65, 85):
            for d in (-10, 0, 10):
                cases.append(("old-slab edge by age", base(age=age, basic_salary=th + d + 50000)))
    # surcharge thresholds incl. marginal relief zone
    for th in (5000000, 10000000, 20000000, 50000000):
        for d in (-10, 0, 10, 5000, 50000, 200000):
            cases.append(("surcharge/marginal relief edge", base(basic_salary=th + d + 50000)))
    # deduction caps
    for v in (149999, 150000, 150001, 300000):
        cases.append(("80C cap", base(basic_salary=1200000, inv_80c=v)))
    for v in (49999, 50000, 50001):
        cases.append(("80CCD(1B) cap", base(basic_salary=1200000, nps_80ccd_1b=v)))
    for age, v in ((30, 25000), (30, 30000), (62, 30000), (62, 60000)):
        cases.append(("80D self (senior cap)", base(age=age, basic_salary=1200000, health_ins_self=v)))
    for ps, v in ((False, 25000), (False, 40000), (True, 40000), (True, 60000)):
        cases.append(("80D parents (senior cap)", base(basic_salary=1200000, health_ins_parents=v, parents_senior=ps)))
    for v in (199999, 200000, 250000):
        cases.append(("24(b) cap", base(basic_salary=1500000, home_loan_interest=v)))
    # HRA: each of the three limbs binding, metro vs non-metro
    for metro in (True, False):
        cases.append(("HRA - actual HRA binds", base(basic_salary=600000, hra_received=100000, rent_paid=400000, metro=metro)))
        cases.append(("HRA - rent-10% binds", base(basic_salary=600000, hra_received=300000, rent_paid=150000, metro=metro)))
        cases.append(("HRA - % of basic binds", base(basic_salary=400000, hra_received=300000, rent_paid=500000, metro=metro)))
        cases.append(("HRA - rent below 10% basic", base(basic_salary=600000, hra_received=200000, rent_paid=50000, metro=metro)))
    cases.append(("zero income", base(basic_salary=0)))
    cases.append(("below standard deduction", base(basic_salary=40000)))
    cases.append(("deductions exceed income", base(basic_salary=300000, inv_80c=150000, home_loan_interest=200000)))
    return cases


def random_cases(fy, n, seed):
    rng = random.Random(seed)
    out = []
    for _ in range(n):
        basic = rng.choice([rng.randint(2, 15), rng.randint(15, 60), rng.randint(60, 300)]) * 10000
        c = base(age=rng.choice([25, 32, 45, 58, 60, 66, 79, 80, 84]),
                 basic_salary=basic,
                 hra_received=round(basic * rng.choice([0, 0.4, 0.5])),
                 other_salary=rng.randint(0, 20) * 25000,
                 rent_paid=rng.choice([0, 120000, 240000, 360000, 600000]),
                 metro=rng.random() < 0.5,
                 inv_80c=rng.choice([0, 50000, 150000, 200000]),
                 nps_80ccd_1b=rng.choice([0, 25000, 50000]),
                 health_ins_self=rng.choice([0, 15000, 25000, 40000]),
                 health_ins_parents=rng.choice([0, 20000, 30000, 55000]),
                 parents_senior=rng.random() < 0.5,
                 home_loan_interest=rng.choice([0, 0, 150000, 250000]))
        out.append(("random profile", c))
    return out


def build(fy, seed):
    raw = edge_cases(fy) + random_cases(fy, 90, seed)
    cases = []
    for i, (tag, c) in enumerate(raw):
        c = dict(c, fy=fy)
        cases.append({"id": f"{fy}-{i:03d}", "tag": tag, "input": c,
                      "expected": {"old": float(tax_old(c)), "new": float(tax_new(c))},
                      "official_check": i % 7 == 0})   # Cases selected for external calculator verification
    return cases


if __name__ == "__main__":
    for fy, seed in (("2024-25", 1), ("2025-26", 2)):
        cases = build(fy, seed)
        p = HERE / f"cases_fy{fy.replace('-', '_')}.json"
        p.write_text(json.dumps(cases, indent=1))
        print(f"{p.name}: {len(cases)} cases, {sum(c['official_check'] for c in cases)} flagged for official check")
