"""ONE command that reproduces every number in RESULTS_A.md / RESULTS_B.md.

    python run_all.py              # fully offline: rules, stats, compiled rules (if reviewed), rule parser
    python run_all.py --llm        # also LLM parts (needs Ollama running, or LLM_BACKEND=gemini + key)
    python run_all.py --only a     # just Project A (or --only b)

LLM responses are cached in .llm_cache/, so a second run costs nothing and is
reproducible. Delete .llm_cache/ to re-query.
"""
import argparse
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = [sys.executable, "-W", "ignore", "-m"]


def step(title, args):
    print(f"\n=== {title} ===", flush=True)
    r = subprocess.run(PY + args, cwd=ROOT)
    if r.returncode:
        print(f"!!! step failed: {title} (continuing)")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--llm", action="store_true")
    ap.add_argument("--only", choices=["a", "b"])
    ap.add_argument("--nrows", default="300000", help="Project B rows to load")
    a = ap.parse_args()

    if a.only in (None, "a"):
        impl = "a,b,c" if a.llm else "a,c"
        parsers = "rules,llm,hybrid" if a.llm else "rules"
        step("A1 generate test suite", ["project_a.tests.generate_cases"])
        step("A1 official-calculator checks", ["project_a.tests.check_official"])
        step("A4 measure FY2024-25", ["project_a.evaluate", "--impl", impl, "--fy", "2024-25", "--parser", parsers])
        step("A5 stale rules on FY2025-26 cases (silent failures)", ["project_a.evaluate", "--impl", "a", "--stale", "--parser", ""])
        step("A5 measure FY2025-26", ["project_a.evaluate", "--impl", impl, "--fy", "2025-26", "--parser", ""])

    if a.only in (None, "b"):
        if not (ROOT / "project_b/data/nyc311_2023.csv").exists() and not (ROOT / "project_b/data/synthetic_311.csv").exists():
            step("B0 no real data - generating synthetic stand-in", ["project_b.synthetic"])
        step("B1 profile raw data", ["project_b.profile_data", "--nrows", a.nrows])
        step("B3-4 measure detectors", ["project_b.evaluate", "--nrows", a.nrows, "--rebuild-ref"] + (["--llm"] if a.llm else []))
        step("B5 hybrid pipeline", ["project_b.pipeline", "--nrows", a.nrows] + (["--llm"] if a.llm else []))
        step("B6 scale projection", ["project_b.scale"])
    print("\nDone. Tables are in project_a/results/ and project_b/results/ - copy them into RESULTS_A.md / RESULTS_B.md.")


if __name__ == "__main__":
    main()
