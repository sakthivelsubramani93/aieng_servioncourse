#!/usr/bin/env python
"""Regenerate schemas/solution_brief.schema.json from the code."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))
from fde_eval.structured import SOLUTION_BRIEF_SCHEMA  # noqa: E402

(ROOT / "schemas" / "solution_brief.schema.json").write_text(json.dumps(SOLUTION_BRIEF_SCHEMA, indent=2))
print("schema exported")
