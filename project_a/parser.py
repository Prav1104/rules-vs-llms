"""Plain-language input -> TaxInput (Task 3).

Two extractors, one validator:
  * rule_extract(text)  - offline regex/keyword parser (English + common Hinglish)
  * llm_extract(text)   - LLM extraction (Ollama offline or Gemini)
  * validate(fields)    - deterministic: decides what is missing / ambiguous and
                          produces clarifying QUESTIONS instead of guessing.
  * parse(text, mode)   - "rules" | "llm" | "hybrid" (rules first; LLM only if the
                          rules leave required fields unknown).

Fields that are simply never mentioned (e.g. no 80C) are set to 0 and listed in
`assumptions` - the user sees exactly what was assumed. Fields whose value
changes the tax and cannot be defaulted safely (age, salary, HRA split, city
when HRA is claimed, parents' age when parents' mediclaim is claimed) trigger a
question.
"""
from __future__ import annotations

import json
import re

from project_a.models import TaxInput

METRO = ["delhi", "new delhi", "mumbai", "bombay", "kolkata", "calcutta", "chennai", "madras"]
NON_METRO = ["bangalore", "bengaluru", "pune", "hyderabad", "noida", "gurgaon", "gurugram", "ahmedabad",
             "jaipur", "lucknow", "chandigarh", "indore", "kochi", "coimbatore", "nagpur", "bhopal",
             "faridabad", "ghaziabad", "thane", "navi mumbai", "sonipat", "surat", "patna", "kanpur"]

# keyword -> field. Order matters: more specific first.
FIELD_KEYWORDS = [
    ("home_loan_interest", r"home\s*loan|housing\s*loan|loan\s*interest|interest\s*on\s*(?:my\s*)?(?:home|house)|byaj|24\s*\(?b\)?"),
    ("health_ins_parents", r"(?:parents?|mummy|papa|mom|dad|mother|father|maa|mata|pita)\S*\s*(?:ka|ki|ke|'s)?\s*(?:health\s*insurance|medical\s*insurance|health\s*policy|mediclaim|health|medical|insurance|policy)|(?:health|medical|mediclaim|insurance)\s*(?:policy\s*)?(?:premium\s*)?(?:for|of)\s*(?:my\s*)?(?:parents?|mom|dad|mother|father|mummy|papa)"),
    ("health_ins_self", r"health\s*insurance|mediclaim|medical\s*insurance|80\s*d|health\s*policy|(?:my\s+)?own\s+policy|my\s+policy"),
    ("nps_80ccd_1b", r"\bnps\b|80\s*ccd|national\s*pension"),
    ("inv_80c", r"80\s*c\b|\bppf\b|\belss\b|\blic\b|\bepf\b|\bpf\b|provident|tax\s*saving|tuition"),
    ("rent_paid", r"\brent\b|kiraya|kiraaya|rental"),
    ("hra_received", r"\bhra\b|house\s*rent\s*allowance"),
    ("basic_salary", r"\bbasic\b"),
    ("other_salary", r"special\s*allowance|bonus|other\s*allowance"),
    ("total_salary", r"salary|\bctc\b|package|\blpa\b|income|earn|kamata|kamati|kamaata|kamaati|tankhwah|tankha|paisa\s*milta|\bpay\b|gross"),
]

AMOUNT = re.compile(
    r"(?:rs\.?|inr|₹)?\s*(\d[\d,]*(?:\.\d+)?)\s*(lpa|lakhs?|lacs?|lac|l\b|crores?|cr\b|k\b|thousand|hazaar|hazar)?",
    re.I)
MONTHLY = re.compile(r"per\s*month|/\s*month|\bpm\b|monthly|a\s*month|mahin[ae]|har\s*mahine|/mo\b|p\.m\.", re.I)
SCALE = {"lpa": 1e5, "lakh": 1e5, "lakhs": 1e5, "lac": 1e5, "lacs": 1e5, "l": 1e5, "crore": 1e7, "crores": 1e7,
         "cr": 1e7, "k": 1e3, "thousand": 1e3, "hazaar": 1e3, "hazar": 1e3}


SEP = re.compile(r"[,;|\n]|\.\s|\.$|\band\b|\baur\b|\bbut\b|\bwhile\b")
PARENT = r"(?:parents?|father|mother|dad|mom|papa|mummy|maa|mata|pita|dono|both)"
AGE_EXPR = r"(?:above|over)\s*(\d{2})\b|(?:age[d]?|\b)\s*(\d{2})\s*(?:\+|years?|yrs?|y/o|yo|saal|plus)"


def _clause(t: str, s: int, e: int) -> tuple[str, str]:
    starts = [m.end() for m in SEP.finditer(t, 0, s)]
    m = SEP.search(t, e)
    return t[(starts[-1] if starts else 0): s], t[e: (m.start() if m else len(t))]


def _amounts(text: str):
    """Yield (value_in_rupees, start, end) for every money-looking number."""
    for m in AMOUNT.finditer(text):
        num = float(m.group(1).replace(",", ""))
        unit = (m.group(2) or "").lower()
        val = num * SCALE.get(unit, 1)
        if not unit and val < 1000:          # bare small numbers are ages/years/percentages
            continue
        _, tail = _clause(text, m.start(), m.end())
        if MONTHLY.search(tail):
            val *= 12
        yield round(val), m.start(), m.end()


def _age(t: str):
    pats = [r"\b(\d{2})\s*(?:years?|yrs?|y/o|yo)\b(?:\s*old)?", r"\bage[d:\s]*(\d{2})\b", r"\b(\d{2})\s*saal",
            r"\bi(?:'m| am)\s*(\d{2})\b", r"\b(\d{2})\s*(?:ka|ki)\s*(?:hu|hoon|hun)\b", r"\bumar\s*(\d{2})",
            r"\b(\d{2})\s*[mf]\b", r"(?:actually|i mean|i meant|sorry|matlab)\s*(\d{2})\b", r"^\s*(\d{2})\s*,"]
    ages = []
    for p in pats:
        for m in re.finditer(p, t):
            if t[m.end(1): m.end(1) + 4].strip().startswith(("-ish", "ish", "lakh", "lpa", "k ", ",000")):
                continue
            ctx = t[max(0, m.start() - 25): m.start()] + " " + t[m.end(): m.end() + 15]
            if re.search(PARENT, ctx):
                continue
            ages.append(int(m.group(1)))
    return sorted(set(ages))


def rule_extract(text: str) -> dict:
    t = " " + text.lower().replace("’", "'").replace("rs.", "rs ") + " "
    fy = re.search(r"(?:fy|financial\s*year)\s*'?(20\d\d)\s*[-/]\s*(\d\d)", t)
    t = re.sub(r"(?:fy|financial\s*year)\s*'?20\d\d\s*[-/]\s*\d\d", lambda m: m.group(0).replace("20", "yy", 1), t)
    found: dict[str, list] = {}
    for val, s, e in _amounts(t):
        before, after = _clause(t, s, e)
        best, best_d = None, 10 ** 9
        for field, pat in FIELD_KEYWORDS:
            for m in re.finditer(pat, before):
                d = len(before) - m.end()
                if d < best_d:
                    best, best_d = field, d
            m = re.search(pat, after)
            if m and m.start() + 5 < best_d:
                best, best_d = field, m.start() + 5
        if best == "health_ins_self":
            context = t[max(0, s - 120):s]
            if re.search(
                PARENT + r".{0,60}\btheir\s+(?:health\s+insurance|insurance|policy|mediclaim)\s*(?:is|of|=|:)?\s*$",
                context
            ):
                best = "health_ins_parents"

        if best is None and re.search(PARENT, before + after) and re.search(r"health|medi|insurance|policy", t):
            best = "health_ins_parents"
        if best is None and (re.search(r"\blpa\b", t[s:e + 4]) or re.search(r"per\s*annum|p\.?a\b|a\s*year|per\s*year|yearly|saal\s*k[ai]", after)):
            best = "total_salary"
        if best:
            found.setdefault(best, []).append(val)

    out: dict = {"conflicts": []}
    for f, vals in found.items():
        uniq = sorted(set(vals))
        out[f] = uniq[0] if len(uniq) == 1 else None
        if len(uniq) > 1:
            out["conflicts"].append(f"{f}: multiple values {uniq}")
    if re.search(r"\d\s*(?:-|to)\s*\d+\s*(?:lakh|lpa|l\b|k\b)|around|approx|roughly|lagbhag|-ish", t):
        out["conflicts"].append("approximate or range values given - need exact figures")
    if re.search(r"(?:sorry|i meant|i mean|actually|matlab|nahi nahi)", t) and any(len(set(v)) > 1 for v in found.values()):
        pass  # already reported as multiple values

    if re.search(
        r"\b(?:max(?:imum|ed)?|full)\s*(?:section\s*)?80\s*c\b|\b80\s*c\s*(?:max(?:imum|ed)?|full)\b",
        t
    ):
        if "inv_80c" not in out:
            out["inv_80c"] = 150000
        elif out["inv_80c"] != 150000:
            out["conflicts"].append(
                "80C: maximum claimed but a different amount mentioned"
            )

    if re.search(r"\bctc\b|cost\s+to\s+company", t):
        if re.search(
            r"employer\s+(?:pf|epf|contribution)|gratuity|non.cash\s+benefits",
            t
        ):
            out["conflicts"].append(
                "CTC includes employer contributions or benefits. "
                "Please provide annual gross salary excluding "
                "non-salary components."
            )

    ages = _age(t)
    out["age"] = ages[0] if len(ages) == 1 else None
    if len(ages) > 1:
        out["conflicts"].append(f"age: multiple values {ages}")
    if out["age"] is None and not ages and re.search(r"super\s*senior", t):
        out["age_hint"] = "80+"
    elif out["age"] is None and not ages and re.search(r"senior\s*citizen|retired", t):
        out["age_hint"] = "60+"

    metro_hit = [c for c in METRO if re.search(rf"\b{c}\b", t)]
    non_hit = [c for c in NON_METRO if re.search(rf"\b{c}\b", t)]
    if "navi mumbai" in non_hit and "mumbai" in metro_hit and not re.search(r"(?<!navi )mumbai", t):
        metro_hit.remove("mumbai")
    if metro_hit and not non_hit:
        out["metro"] = True
    elif non_hit and not metro_hit:
        out["metro"] = False
    elif metro_hit and non_hit:
        out["metro"] = None
        out["conflicts"].append(f"city: mentions {metro_hit + non_hit}")
    elif re.search(r"\bnon[- ]?metro\b|tier\s*2|small\s*city", t):
        out["metro"] = False
    elif re.search(r"\bmetro\b", t):
        out["metro"] = True

    if "health_ins_parents" in out or re.search(PARENT + r".{0,40}(?:health|medi|insurance)", t):
        flags = set()
        for pm in re.finditer(PARENT, t):
            win = t[max(0, pm.start() - 15): pm.end() + 60]
            if re.search(r"senior|retired", win):
                flags.add(True)
            for am in re.finditer(AGE_EXPR, win):
                flags.add(int(am.group(1) or am.group(2)) >= 60)
        if len(flags) == 1:
            out["parents_senior"] = flags.pop()
        elif len(flags) > 1:
            out["parents_senior"] = None
            out["conflicts"].append("parents' age: both senior and non-senior mentioned")
    if re.search(r"no\s*rent|own\s*(?:house|home|flat)|live\s*with\s*(?:my\s*)?parents|ghar\s*apna|apne\s*ghar", t) \
            and "rent_paid" not in out:
        out["rent_paid"] = 0
    if re.search(r"no\s*hra|don'?t\s*get\s*hra|hra\s*nahi", t):
        out["hra_received"] = 0
    if re.search(r"new\s*regime", t) and re.search(r"no\s*(?:investment|deduction)", t):
        out.setdefault("inv_80c", 0)
    if fy:
        out["fy"] = f"{fy.group(1)}-{fy.group(2)}"
    return out


LLM_PROMPT = """Extract tax inputs from this Indian salaried person's description (it may be Hinglish,
incomplete or contradictory). Annual amounts in rupees (convert lakh/LPA/k/crore and monthly->annual).
Use null when the text does not say it. NEVER guess. List every contradiction.

Description: \"\"\"{text}\"\"\"

Return JSON: {{"age": int|null, "total_salary": number|null, "basic_salary": number|null,
"hra_received": number|null, "other_salary": number|null, "rent_paid": number|null,
"metro": true|false|null, "inv_80c": number|null, "nps_80ccd_1b": number|null,
"health_ins_self": number|null, "health_ins_parents": number|null, "parents_senior": true|false|null,
"home_loan_interest": number|null, "fy": "2024-25"|"2025-26"|null, "conflicts": [str]}}
(metro = Delhi, Mumbai, Kolkata or Chennai only; Noida/Gurgaon/Bangalore/Pune are NOT metro.)"""


def llm_extract(text: str, use_cache: bool = True) -> dict:
    from common import llm
    r = llm.call(LLM_PROMPT.format(text=text), use_cache=use_cache)
    d = r.data if isinstance(r.data, dict) else {}
    d = {k: v for k, v in d.items() if v is not None}
    d.setdefault("conflicts", [])
    return d


QUESTIONS = {
    "age": "How old are you? (Age decides your old-regime slab and 80D limit.)",
    "salary": "What is your total annual salary (CTC/gross, before tax)?",
    "basic_for_hra": "To work out your HRA exemption I need your basic salary (+DA). How much is it per year?",
    "hra_amount": "You pay rent - how much HRA is in your salary slip (per month or per year)? Say 0 if none.",
    "metro": "Which city do you live in? (Delhi/Mumbai/Kolkata/Chennai get 50% HRA, others 40%.)",
    "parents_senior": "Is either of your parents 60 or older? (Raises the 80D limit for their insurance.)",
    "age_exact": "You mentioned being a senior citizen - what is your exact age? (60-79 and 80+ have different slabs.)",
}


def validate(f: dict) -> dict:
    """Decide: ready to compute, or which clarifying questions to ask."""
    q, assumptions = [], []
    for c in f.get("conflicts", []):
        q.append(f"I found conflicting information ({c}). Which is correct?")
    if f.get("age") is None:
        q.append(QUESTIONS["age_exact"] if f.get("age_hint") else QUESTIONS["age"])
    total, basic = f.get("total_salary"), f.get("basic_salary")
    hra, rent = f.get("hra_received"), f.get("rent_paid") or 0
    if total is None and basic is None:
        q.append(QUESTIONS["salary"])
    if rent > 0:
        if hra is None:
            q.append(QUESTIONS["hra_amount"])
        elif hra > 0:
            if basic is None:
                q.append(QUESTIONS["basic_for_hra"])
            if f.get("metro") is None:
                q.append(QUESTIONS["metro"])
    if (f.get("health_ins_parents") or 0) > 0 and f.get("parents_senior") is None:
        q.append(QUESTIONS["parents_senior"])

    fields = None
    if not q:
        hra = hra or 0
        if basic is None:
            basic = total - hra - (f.get("other_salary") or 0)
            assumptions.append("basic_salary = total salary - HRA - other (no HRA exemption depends on it)")
            other = f.get("other_salary") or 0
        else:
            other = f.get("other_salary")
            if other is None:
                other = max(0, (total or 0) - basic - hra)
        fields = dict(age=f["age"], basic_salary=basic, hra_received=hra, other_salary=other,
                      rent_paid=rent, metro=bool(f.get("metro")), fy=f.get("fy") or "2024-25")
        for k in ("inv_80c", "nps_80ccd_1b", "health_ins_self", "health_ins_parents", "home_loan_interest"):
            fields[k] = f.get(k) or 0
            if f.get(k) is None:
                assumptions.append(f"{k} = 0 (not mentioned)")
        fields["parents_senior"] = bool(f.get("parents_senior"))
        if total is not None and basic + hra + other > total * 1.001 and f.get("basic_salary") is not None:
            q.append(f"Your components (basic {basic:,.0f} + HRA {hra:,.0f} + other {other:,.0f}) exceed the "
                     f"total salary {total:,.0f} you mentioned. Which is right?")
            fields = None
    return {"ready": not q, "questions": q, "fields": fields, "assumptions": assumptions}


def parse(text: str, mode: str = "rules") -> dict:
    if mode == "rules":
        raw = rule_extract(text)
    elif mode == "llm":
        raw = llm_extract(text)
    else:  # hybrid
        raw = rule_extract(text)
        if validate(raw)["questions"]:
            from common import llm
            if llm.llm_available():
                l = llm_extract(text)
                for k, v in l.items():
                    if raw.get(k) is None and v is not None and k != "conflicts":
                        raw[k] = v
                raw["conflicts"] = sorted(set(raw.get("conflicts", [])) | set(l.get("conflicts", [])))
    v = validate(raw)
    v["extracted"] = raw
    if v["ready"]:
        try:
            v["input"] = TaxInput.from_dict(v["fields"])
        except (ValueError, TypeError) as e:
            v["ready"] = False
            v["questions"].append(
                f"Please correct your input: {e}"
            )
            v["fields"] = None
    return v


if __name__ == "__main__":
    import sys
    res = parse(" ".join(sys.argv[1:]) or "I'm 28, earn 18 LPA in Bangalore, pay 25k rent per month, HRA 40k pm, basic 60k pm")
    res.pop("input", None)
    print(json.dumps(res, indent=2, default=str))
