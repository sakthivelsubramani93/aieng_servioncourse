#!/usr/bin/env python
"""CLI: run the traced multi-agent workflow.

  python run_demo.py                       # all scenarios in one Langfuse session
  python run_demo.py --scenarios happy     # one scenario
  python run_demo.py --scenarios happy,flaky --requirement "your text"
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from fde_obs.reporting import results_table, stage_table, write_reports  # noqa: E402
from fde_obs.workflow import DEFAULT_REQUIREMENT, SCENARIOS, run_scenarios  # noqa: E402


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--scenarios", default="all", help=f"comma list or 'all'. Options: {', '.join(SCENARIOS)}")
    p.add_argument("--requirement", default=DEFAULT_REQUIREMENT)
    p.add_argument("--out", default="reports")
    args = p.parse_args()

    names = list(SCENARIOS) if args.scenarios == "all" else [s.strip() for s in args.scenarios.split(",")]
    results = run_scenarios(names, args.requirement)

    print("\n" + results_table(results))
    for r in results:
        if r["stage_timings"]:
            print(f"\n--- {r['scenario']} stage breakdown ---\n{stage_table(r)}")
        if r["trace_url"]:
            print(f"trace: {r['trace_url']}")
        for e in r["errors"]:
            print(f"  ! {e}")
    j, m = write_reports(results, args.out)
    print(f"\nReports written: {j}  {m}")


if __name__ == "__main__":
    main()
