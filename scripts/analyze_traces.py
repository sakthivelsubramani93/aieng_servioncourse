#!/usr/bin/env python
"""Step 7 helper - pull traces back from Langfuse and surface optimisation signals.

  python scripts/analyze_traces.py --session-id day19-20260101-120000
  python scripts/analyze_traces.py            # latest 20 traces tagged day19
Also prints averages from reports/run_summary.json if present.
"""
import argparse
import json
import sys
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "src"))

from fde_obs.tracing import init_langfuse  # noqa: E402


def local_report(path: Path):
    if not path.exists():
        return
    runs = json.loads(path.read_text())
    print("== Local run summary ==")
    by_stage: dict[str, list[float]] = {}
    for r in runs:
        for st, sec in r["stage_timings"].items():
            by_stage.setdefault(st, []).append(sec)
    for st, vals in sorted(by_stage.items(), key=lambda kv: -mean(kv[1])):
        print(f"  {st:<22} avg {mean(vals):6.2f}s  max {max(vals):6.2f}s  (n={len(vals)})")
    ok = [r for r in runs if r["status"] == "success"]
    if ok:
        print(f"  avg cost (success runs): ${mean(r['total_cost_usd'] for r in ok):.6f}")
        print(f"  avg tokens (success runs): {mean(r['total_tokens'] for r in ok):.0f}")
    bad = [r for r in runs if r["status"] != "success"]
    print(f"  non-success runs: {len(bad)}/{len(runs)}")
    for r in bad:
        print(f"    - {r['scenario']}: {r['status']} | {'; '.join(r['errors'])[:140]}")


def remote_report(session_id: str | None, limit: int):
    client = init_langfuse()
    if client is None:
        print("Langfuse not configured - skipping remote analysis.")
        return
    kwargs = {"limit": limit}
    if session_id:
        kwargs["session_id"] = session_id
    else:
        kwargs["tags"] = ["day19"]
    traces = client.api.trace.list(**kwargs).data
    print(f"\n== Langfuse traces ({len(traces)}) ==")
    for t in traces:
        print(
            f"  {t.id[:8]}  {str(t.name):<28} latency={getattr(t, 'latency', None)}s "
            f"cost=${getattr(t, 'total_cost', None)}  tags={t.tags}"
        )
    lat = [t.latency for t in traces if getattr(t, "latency", None)]
    if lat:
        lat.sort()
        print(f"  p50={lat[len(lat) // 2]:.2f}s  max={lat[-1]:.2f}s")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--session-id")
    ap.add_argument("--limit", type=int, default=20)
    a = ap.parse_args()
    local_report(ROOT / "reports" / "run_summary.json")
    remote_report(a.session_id, a.limit)
