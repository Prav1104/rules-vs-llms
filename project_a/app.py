"""Interactive CLI: describe yourself in plain language, get tax under both regimes.

    python -m project_a.app                       # offline (rule parser + hand-coded rules)
    python -m project_a.app --parser hybrid       # rule parser, LLM fallback for unclear text
    python -m project_a.app --rules compiled      # run the reviewed LLM-compiled rules
"""
import argparse

from project_a import engine, parser


def show(res: dict) -> None:
    for reg in ("old", "new"):
        r = res[reg]
        print(f"\n== {reg.upper()} REGIME (FY {res['fy']}) ==")
        for l in r["lines"]:
            print(f"  {l['step']:<45} {l['amount']:>14,.2f}   [{l['clause']}]")
    print(f"\nRecommended: {res['recommended'].upper()} regime. {res['explanation']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--parser", default="rules", choices=["rules", "llm", "hybrid"])
    ap.add_argument("--rules", default="rules", choices=["rules", "compiled"])
    a = ap.parse_args()
    text = input("Describe your salary situation:\n> ")
    while True:
        p = parser.parse(text, a.parser)
        if p["ready"]:
            break
        for q in p["questions"]:
            print("?", q)
        ans = input("> ").strip()
        if ans.isdigit() and int(ans) < 120 and any("old are you" in q or "exact age" in q for q in p["questions"]):
            ans = f"age {ans}"
        text += ". " + ans
    if p["assumptions"]:
        print("Assumed:", "; ".join(p["assumptions"]))
    show(engine.compute(p["input"], source=a.rules))


if __name__ == "__main__":
    main()
