"""Independent reference implementation used to generate expected values.

Written deliberately in a *different style* from engine.py (plain if/else, all
numbers hard-coded, no JSON rules) so that a bug in the rule file or the
generic engine is not silently copied into the expected answers.

NOTE: both files were AI-assisted. Independence from the official calculator
comes only from project_a/tests/official_checks.csv (populated through manual reference verification).
"""
from decimal import ROUND_HALF_UP, Decimal as D


def r10(x):
    return (D(x) / 10).quantize(D(1), rounding=ROUND_HALF_UP) * 10


def _old_slab(ti, age):
    if age >= 80:
        b = [(500000, 0), (1000000, D("0.20")), (None, D("0.30"))]
    elif age >= 60:
        b = [(300000, 0), (500000, D("0.05")), (1000000, D("0.20")), (None, D("0.30"))]
    else:
        b = [(250000, 0), (500000, D("0.05")), (1000000, D("0.20")), (None, D("0.30"))]
    return _band(ti, b)


def _new_slab(ti, fy):
    if fy == "2024-25":
        b = [(300000, 0), (700000, D("0.05")), (1000000, D("0.10")), (1200000, D("0.15")),
             (1500000, D("0.20")), (None, D("0.30"))]
    else:
        b = [(400000, 0), (800000, D("0.05")), (1200000, D("0.10")), (1600000, D("0.15")),
             (2000000, D("0.20")), (2400000, D("0.25")), (None, D("0.30"))]
    return _band(ti, b)


def _band(ti, bands):
    t, lo = D(0), D(0)
    for hi, rate in bands:
        if hi is None or ti <= hi:
            return t + (ti - lo) * rate
        t += (D(hi) - lo) * rate
        lo = D(hi)
    return t


def _surcharge_with_relief(ti, tax, slabfn, bands):
    # bands: list of (threshold, rate) ascending
    rate = prev = D(0)
    th = None
    for t, r in bands:
        if ti > t:
            prev, rate, th = rate, D(r), D(t)
    if th is None:
        return D(0)
    s = tax * rate
    limit = slabfn(th) * (1 + prev) + (ti - th)
    return min(s, max(D(0), limit - tax))


def tax_old(c):
    basic, hra, other = D(c["basic_salary"]), D(c.get("hra_received", 0)), D(c.get("other_salary", 0))
    gross = basic + hra + other
    ex = D(0)
    rent = D(c.get("rent_paid", 0))
    if hra > 0 and rent > 0:
        ex = max(D(0), min(hra, rent - basic / 10, basic * (D("0.5") if c.get("metro") else D("0.4"))))
    sal = max(D(0), gross - ex - min(D(50000), gross - ex))
    gti = max(D(0), sal - min(D(c.get("home_loan_interest", 0)), D(200000)))
    age = c["age"]
    d = min(D(c.get("inv_80c", 0)), D(150000)) + min(D(c.get("nps_80ccd_1b", 0)), D(50000))
    d += min(D(c.get("health_ins_self", 0)), D(50000) if age >= 60 else D(25000))
    d += min(D(c.get("health_ins_parents", 0)), D(50000) if c.get("parents_senior") else D(25000))
    ti = r10(max(D(0), gti - d))
    tax = _old_slab(ti, age)
    if ti <= 500000:
        tax -= min(tax, D(12500))
    s = _surcharge_with_relief(ti, tax, lambda x: _old_slab(x, age),
                               [(5000000, "0.10"), (10000000, "0.15"), (20000000, "0.25"), (50000000, "0.37")])
    return r10((tax + s) * D("1.04"))


def tax_new(c):
    fy = c.get("fy", "2024-25")
    gross = D(c["basic_salary"]) + D(c.get("hra_received", 0)) + D(c.get("other_salary", 0))
    ti = r10(max(D(0), gross - D(75000)))
    tax = _new_slab(ti, fy)
    lim, mx = (D(700000), D(25000)) if fy == "2024-25" else (D(1200000), D(60000))
    if ti <= lim:
        tax -= min(tax, mx)
    elif tax > ti - lim:          # marginal relief on the rebate
        tax = ti - lim
    s = _surcharge_with_relief(ti, tax, lambda x: _new_slab(x, fy),
                               [(5000000, "0.10"), (10000000, "0.15"), (20000000, "0.25")])
    return r10((tax + s) * D("1.04"))
