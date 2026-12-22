"""Console / markdown / JSON reports for latency, tokens, cost and failures."""
from __future__ import annotations

import json
from pathlib import Path


def results_table(results: list[dict]) -> str:
    head = "| scenario | status | latency (s) | slowest stage | tokens in/out | est. cost (USD) | retrieval | errors |\n"
    head += "|---|---|---|---|---|---|---|---|\n"
    rows = []
    for r in results:
        rows.append(
            f"| {r['scenario']} | {r['status']} | {r['total_latency_s']} | {r['bottleneck_stage']} "
            f"| {r['total_input_tokens']}/{r['total_output_tokens']} | {r['total_cost_usd']:.6f} "
            f"| {r['retrieval_status']} | {len(r['errors'])} |"
        )
    return head + "\n".join(rows)


def stage_table(result: dict) -> str:
    lines = ["| stage | seconds | share % | model | in tok | out tok | cost USD |", "|---|---|---|---|---|---|---|"]
    for stage, secs in result["stage_timings"].items():
        u = result["usage"].get(stage, {})
        lines.append(
            f"| {stage} | {secs} | {result['stage_time_share_pct'].get(stage, 0)} | {u.get('model', '-')} "
            f"| {u.get('input_tokens', '-')} | {u.get('output_tokens', '-')} | {u.get('estimated_cost_usd', '-')} |"
        )
    return "\n".join(lines)


def write_reports(results: list[dict], out_dir: str | Path = "reports") -> tuple[Path, Path]:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    slim = [{k: v for k, v in r.items() if k not in ("design", "review")} for r in results]
    json_path = out / "run_summary.json"
    json_path.write_text(json.dumps(slim, indent=2, default=str))

    md = ["# Day 19 – run summary\n", results_table(results), "\n"]
    for r in results:
        md.append(f"\n## {r['scenario']} ({r['status']})\n")
        if r.get("trace_url"):
            md.append(f"Trace: {r['trace_url']}\n")
        if r["stage_timings"]:
            md.append(stage_table(r) + "\n")
        for e in r["errors"]:
            md.append(f"- ⚠️ {e}")
    md_path = out / "run_summary.md"
    md_path.write_text("\n".join(md))
    return json_path, md_path
