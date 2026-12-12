"""Reproduce the Project A and Project B evaluations.

Usage:
    python run_all.py
    python run_all.py --llm
    python run_all.py --only a
    python run_all.py --only b
"""

import argparse
import csv
import os
import shutil
import subprocess
import sys
from pathlib import Path

import certifi


ROOT = Path(__file__).resolve().parent
PY = [sys.executable, "-m"]

DATA = ROOT / "project_b/data/nyc311_2023.csv"
HISTORICAL = ROOT / "benchmarks/historical"

# Configure SSL certificates for HTTPS downloads.
os.environ.setdefault("SSL_CERT_FILE", certifi.where())


def step(title, args):
    print(f"\n=== {title} ===", flush=True)

    subprocess.run(
        PY + args,
        cwd=ROOT,
        check=True
    )

    print(f"Completed: {title}", flush=True)


def preserve_historical_results():
    """Archive existing benchmark results without overwriting archives."""

    for project in ("project_a", "project_b"):
        source = ROOT / project / "results"
        destination = HISTORICAL / project

        if source.exists() and not destination.exists():
            shutil.copytree(source, destination)

            print(
                f"Archived historical results: {project}",
                flush=True
            )


def dataset_rows():
    """Count actual CSV records, excluding the header."""

    if not DATA.exists():
        return 0

    with DATA.open(encoding="utf-8", newline="") as f:
        reader = csv.reader(f)
        next(reader, None)

        return sum(1 for row in reader if row)


def ensure_dataset():
    """Download and validate the real NYC 311 dataset."""

    expected_rows = 300000
    rows = dataset_rows()

    if rows < expected_rows:
        print(
            f"Dataset missing or incomplete: {rows:,} rows",
            flush=True
        )

        DATA.unlink(missing_ok=True)

        step(
            "Download real NYC 311 dataset",
            [
                "project_b.download",
                "--random-days", "60",
                "--per-day", "5000"
            ]
        )

    rows = dataset_rows()

    if rows < expected_rows:
        raise RuntimeError(
            f"Incomplete dataset: {rows:,} rows. "
            f"Expected at least {expected_rows:,}."
        )

    print(
        f"Dataset verified: {rows:,} rows",
        flush=True
    )


def main():
    parser = argparse.ArgumentParser(
        description="Reproduce Project A and Project B evaluations."
    )

    parser.add_argument(
        "--llm",
        action="store_true",
        help="Include live Gemini-dependent evaluations."
    )

    parser.add_argument(
        "--only",
        choices=["a", "b"],
        help="Run only the selected project."
    )

    parser.add_argument(
        "--nrows",
        type=int,
        default=300000,
        help="Number of NYC 311 records to use."
    )

    args = parser.parse_args()

    if not 1 <= args.nrows <= 300000:
        parser.error("--nrows must be between 1 and 300000.")

    nrows = str(args.nrows)

    # Preserve existing benchmark artifacts before evaluation.
    preserve_historical_results()

    # ---------------------------------------------------------
    # PROJECT A: RULES VS LLMs FOR TAX CALCULATION
    # ---------------------------------------------------------

    if args.only in (None, "a"):

        implementations = (
            "a,b,c" if args.llm else "a,c"
        )

        parsers = (
            "rules,llm,hybrid"
            if args.llm else "rules"
        )

        step(
            "A1 Generate test suite",
            ["project_a.tests.generate_cases"]
        )

        step(
            "A1 Official calculator verification",
            ["project_a.tests.check_official"]
        )

        step(
            "A4 FY 2024-25 evaluation",
            [
                "project_a.evaluate",
                "--impl", implementations,
                "--fy", "2024-25",
                "--parser", parsers
            ]
        )

        step(
            "A5 Stale-rule experiment",
            [
                "project_a.evaluate",
                "--impl", "a",
                "--stale",
                "--parser", ""
            ]
        )

        step(
            "A5 FY 2025-26 evaluation",
            [
                "project_a.evaluate",
                "--impl", implementations,
                "--fy", "2025-26",
                "--parser", ""
            ]
        )

    # ---------------------------------------------------------
    # PROJECT B: DATA QUALITY AND ANOMALY DETECTION
    # ---------------------------------------------------------

    if args.only in (None, "b"):

        ensure_dataset()

        step(
            "B1 Real-data profiling",
            [
                "project_b.profile_data",
                "--nrows", nrows
            ]
        )

        detector_args = [
            "project_b.evaluate",
            "--nrows", nrows,
            "--rebuild-ref"
        ]

        if args.llm:
            detector_args.append("--llm")

        step(
            "B3-B4 Detector evaluation",
            detector_args
        )

        step(
            "B5 Optimized hybrid pipeline",
            [
                "project_b.pipeline",
                "--nrows", nrows
            ]
        )

        step(
            "B6 Scale projection",
            ["project_b.scale"]
        )

    # ---------------------------------------------------------
    # FINAL SUMMARY
    # ---------------------------------------------------------

    print("\n" + "=" * 60)
    print("All requested subprocesses completed.")
    print("=" * 60)

    print("\nFresh evaluation results:")
    print("  project_a/results/")
    print("  project_b/results/")

    print("\nArchived benchmark results:")
    print("  benchmarks/historical/project_a/")
    print("  benchmarks/historical/project_b/")

    if not args.llm:
        print(
            "\nOffline mode: LLM-dependent experiments "
            "were not requested."
        )
    else:
        print(
            "\nLive LLM evaluation mode requested."
        )

    print(
        "\nHistorical benchmark artifacts remain "
        "the reference for recorded comparisons."
    )


if __name__ == "__main__":
    try:
        main()

    except KeyboardInterrupt:
        print(
            "\nEvaluation interrupted by user.",
            file=sys.stderr
        )
        sys.exit(130)

    except subprocess.CalledProcessError as error:
        print(
            f"\nEvaluation failed: {error}",
            file=sys.stderr
        )
        sys.exit(error.returncode or 1)

    except Exception as error:
        print(
            f"\nEvaluation failed: {error}",
            file=sys.stderr
        )
        sys.exit(1)