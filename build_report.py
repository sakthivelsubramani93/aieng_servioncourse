#!/usr/bin/env python
"""Step 8 - generate reports/evaluation_report.md (+ eval_results.json)."""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))
from fde_eval.report import build_report  # noqa: E402

if __name__ == "__main__":
    md, _ = build_report()
    print(md[:1500], "\n...\nwritten to reports/evaluation_report.md")
