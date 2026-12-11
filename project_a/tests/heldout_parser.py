import json
from project_a.parser import parse

cases = [
    (
        "I am 34. Salary 22 lakh per annum.",
        {"age": 34, "basic_salary": 2200000}
    ),
    (
        "Age 42. Salary 1 lakh per month.",
        {"age": 42, "basic_salary": 1200000}
    ),
    (
        "I am 29. Salary 14 LPA. Full 80C.",
        {"age": 29, "basic_salary": 1400000,
         "inv_80c": 150000}
    ),
    (
        "Age 45. Salary 25 lakh. NPS 50000.",
        {"age": 45, "basic_salary": 2500000,
         "nps_80ccd_1b": 50000}
    ),
    (
        "I am 32. Salary 18 lakh. FY 2025-26.",
        {"age": 32, "basic_salary": 1800000,
         "fy": "2025-26"}
    ),
    (
        "Age 65. Salary 10 lakh. My own policy is 40000.",
        {"age": 65, "basic_salary": 1000000,
         "health_ins_self": 40000}
    ),
    (
        "Salary 15 lakh per annum.",
        None
    ),
    (
        "I am 35. Salary around 20 lakh.",
        None
    ),
    (
        "Age 28. Salary 18 lakh. Rent 25000 monthly.",
        None
    ),
    (
        "Age 40. Salary 15 lakh. FY 2030-31.",
        None
    ),
    (
        "Age 31. Salary 12 lakh. Salary 16 lakh.",
        None
    ),
    (
        "Age 36. CTC 20 lakh including employer PF.",
        None
    ),
]

results = []
correct = 0

for i, (text, expected) in enumerate(cases, 1):
    try:
        r = parse(text, mode="rules")

        if expected is None:
            passed = not r["ready"]
        else:
            passed = r["ready"] and all(
                r["fields"].get(k) == v
                for k, v in expected.items()
            )

        result = {
            "case": i,
            "text": text,
            "expected": expected,
            "passed": passed,
            "ready": r["ready"],
            "fields": r.get("fields"),
            "questions": r.get("questions")
        }

    except Exception as e:
        passed = False
        result = {
            "case": i,
            "text": text,
            "passed": False,
            "error": str(e)
        }

    correct += int(passed)
    results.append(result)

    print(f"Case {i}: {'PASS' if passed else 'FAIL'}")

    if not passed:
        print(json.dumps(result, indent=2))

summary = {
    "total": len(cases),
    "correct": correct,
    "accuracy_pct": 100 * correct / len(cases),
    "results": results
}

with open("project_a/results/heldout_parser.json", "w") as f:
    json.dump(summary, f, indent=2)

print(f"\nAccuracy: {correct}/{len(cases)}")
print(f"Percentage: {summary['accuracy_pct']:.2f}%")
print("Results saved successfully.")
