"""Deterministic tax engine (implementation A, and the runtime for implementation C).

The *law* lives in a JSON rule file (project_a/rules/fy*.json for the hand-coded
rules, project_a/compiled/fy*.json for the LLM-compiled rules). This module only
knows the *shape* of Indian salary tax: exemptions -> deductions -> slabs ->
rebate -> surcharge (+ marginal relief) -> cess -> rounding.

Every rupee in the output is a `Line` carrying the clause it came from, so the
answer is fully traceable.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

from project_a.models import TaxInput

HERE = Path(__file__).resolve().parent
D = Decimal


def load_rules(fy: str = "2024-25", source: str = "rules", allow_unreviewed: bool = False) -> dict:
    """source = 'rules' (hand-coded) or 'compiled' (LLM-compiled; must be reviewed)."""
    path = HERE / source / f"fy{fy.replace('-', '_')}.json"
    d = json.loads(path.read_text())
    if source == "compiled" and not d.get("_reviewed") and not allow_unreviewed:
        raise RuntimeError(f"{path.name} has not been reviewed - run `python -m project_a.compiler review`")
    return d


def _r(x: Decimal, nearest: int) -> Decimal:
    """Round to the nearest multiple (s.288A / s.288B: 5 and above rounds up)."""
    n = D(nearest)
    return (x / n).quantize(D(1), rounding=ROUND_HALF_UP) * n


@dataclass
class Line:
    step: str
    amount: Decimal
    clause: str

    def to_dict(self):
        return {"step": self.step, "amount": float(self.amount), "clause": self.clause}


@dataclass
class RegimeResult:
    regime: str
    gross_salary: Decimal
    taxable_income: Decimal
    tax: Decimal                    # final tax payable, rounded
    lines: list[Line] = field(default_factory=list)

    def to_dict(self):
        return {"regime": self.regime, "gross_salary": float(self.gross_salary),
                "taxable_income": float(self.taxable_income), "tax": float(self.tax),
                "lines": [l.to_dict() for l in self.lines]}


def slab_tax(income: Decimal, slabs: list[dict]) -> Decimal:
    tax, lower = D(0), D(0)
    for s in slabs:
        upper = D(s["upto"]) if s["upto"] is not None else None
        if income <= lower:
            break
        top = income if upper is None else min(income, upper)
        tax += (top - lower) * D(str(s["rate"]))
        if upper is None:
            break
        lower = upper
    return tax


def _age_key(regime_cfg: dict, age: int) -> str:
    slabs = regime_cfg["slabs"]
    if "all" in slabs:
        return "all"
    if age >= 80:
        return "80_plus"
    if age >= 60:
        return "60_to_79"
    return "below_60"


def _surcharge(income: Decimal, tax: Decimal, slabs: list[dict], sc: dict) -> tuple[Decimal, Decimal]:
    """Returns (surcharge, marginal_relief_given)."""
    bands = sorted(sc["bands"], key=lambda b: b["above"])
    rate, prev_rate, threshold = D(0), D(0), None
    for b in bands:
        if income > D(b["above"]):
            prev_rate, rate, threshold = rate, D(str(b["rate"])), D(b["above"])
    if threshold is None:
        return D(0), D(0)
    surcharge = tax * rate
    if not sc.get("marginal_relief"):
        return surcharge, D(0)
    # Tax + surcharge may not exceed (tax + surcharge at the threshold) + (income - threshold)
    tax_at_t = slab_tax(threshold, slabs)
    cap = tax_at_t * (1 + prev_rate) + (income - threshold)
    if tax + surcharge > cap:
        relief = tax + surcharge - cap
        return surcharge - relief, relief
    return surcharge, D(0)


def compute_regime(inp: TaxInput, rules: dict, regime: str) -> RegimeResult:
    cfg = rules["regimes"][regime]
    ded = cfg["deductions"]
    L: list[Line] = []
    add = lambda step, amt, clause: L.append(Line(step, D(amt), clause))  # noqa: E731

    basic, hra = D(str(inp.basic_salary)), D(str(inp.hra_received))
    gross = basic + hra + D(str(inp.other_salary))
    add("Gross salary", gross, "ITA s.17(1) - salary as stated by user")

    # HRA exemption
    hra_ex = D(0)
    h = ded["hra"]
    if h["allowed"] and hra > 0 and inp.rent_paid > 0:
        pct = D(str(h["metro_pct"] if inp.metro else h["non_metro_pct"]))
        hra_ex = max(D(0), min(hra, D(str(inp.rent_paid)) - D(str(h["rent_excess_pct"])) * basic, pct * basic))
        add("Less: HRA exemption", -hra_ex, h["clause"])

    sd = min(D(cfg["standard_deduction"]["amount"]), gross - hra_ex)
    add("Less: standard deduction", -sd, cfg["standard_deduction"]["clause"])
    salary_income = max(D(0), gross - hra_ex - sd)

    hp_loss = D(0)
    if ded["24b"]["allowed"] and inp.home_loan_interest > 0:
        hp_loss = min(D(str(inp.home_loan_interest)), D(ded["24b"]["cap"]))
        add("Less: home-loan interest (self-occupied)", -hp_loss, ded["24b"]["clause"])
    gti = max(D(0), salary_income - hp_loss)

    via = D(0)
    def deduct(key, claimed, senior=False, label=""):
        nonlocal via
        d = ded[key]
        if not d["allowed"] or claimed <= 0:
            return
        cap = D(d["cap_senior"] if senior and "cap_senior" in d else d["cap"])
        amt = min(D(str(claimed)), cap, gti - via)
        if amt > 0:
            via += amt
            add(f"Less: {label}", -amt, d["clause"])

    deduct("80c", inp.inv_80c, label="s.80C investments")
    deduct("80ccd_1b", inp.nps_80ccd_1b, label="s.80CCD(1B) NPS")
    deduct("80d_self", inp.health_ins_self, senior=inp.age >= 60, label="s.80D self/family")
    deduct("80d_parents", inp.health_ins_parents, senior=inp.parents_senior, label="s.80D parents")

    rnd = rules["rounding"]
    taxable = _r(gti - via, rnd["income_to_nearest"])
    add("Taxable income (rounded)", taxable, rnd["clause_income"])

    slabs = cfg["slabs"][_age_key(cfg, inp.age)]
    tax = slab_tax(taxable, slabs)
    add("Tax on slabs", tax, cfg["slab_clause"])

    rb = cfg["rebate_87a"]
    rebate = D(0)
    if taxable <= D(rb["income_limit"]):
        rebate = min(tax, D(rb["max_rebate"]))
    elif rb.get("marginal_relief"):
        excess = taxable - D(rb["income_limit"])
        if tax > excess:
            rebate = tax - excess
    if rebate > 0:
        add("Less: rebate u/s 87A", -rebate, rb["clause"])
    tax -= rebate

    surcharge, relief = _surcharge(taxable, tax, slabs, cfg["surcharge"])
    if surcharge > 0:
        add("Add: surcharge" + (" (after marginal relief)" if relief > 0 else ""), surcharge, cfg["surcharge"]["clause"])
    cess = (tax + surcharge) * D(str(rules["cess"]["rate"]))
    if cess > 0:
        add("Add: health & education cess", cess, rules["cess"]["clause"])
    total = _r(tax + surcharge + cess, rnd["tax_to_nearest"])
    add("Total tax payable (rounded)", total, rnd["clause_tax"])
    return RegimeResult(regime, gross, taxable, total, L)


def compute(inp: TaxInput, rules: dict | None = None,
            source: str = "rules",
            allow_stale: bool = False) -> dict:
    rules = rules or load_rules(inp.fy, source)

    if rules["fy"] != inp.fy and not allow_stale:
        raise ValueError(
            f"Financial year mismatch: requested {inp.fy}, "
            f"but loaded rules for {rules['fy']}"
        )
    old = compute_regime(inp, rules, "old")
    new = compute_regime(inp, rules, "new")
    better = "new" if new.tax <= old.tax else "old"   # tie -> new (default regime u/s 115BAC)
    saving = abs(old.tax - new.tax)
    why = (f"The {better} regime costs Rs {min(old.tax, new.tax):,.0f} vs Rs {max(old.tax, new.tax):,.0f}"
           f" - you save Rs {saving:,.0f}.")
    if better == "old":
        why += " Your exemptions/deductions (HRA, 80C, 80D, home loan ...) outweigh the lower new-regime slabs."
    else:
        why += " The lower slabs + higher standard deduction/rebate beat your available deductions."
    return {"fy": rules["fy"], "old": old.to_dict(), "new": new.to_dict(),
            "recommended": better, "saving": float(saving), "explanation": why}


def is_traceable(result: dict) -> bool:
    """Every line that carries rupees must cite a clause."""
    return all(l["clause"] for r in ("old", "new") for l in result[r]["lines"])
