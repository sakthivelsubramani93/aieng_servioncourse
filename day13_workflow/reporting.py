"""Pretty-printing helpers for terminal and notebook output."""


def format_run(query: str, state: dict) -> str:
    lines = ["=" * 78, f"QUERY : {query}", "=" * 78, "", "Execution trace:"]
    for i, step in enumerate(state.get("trace", []), 1):
        lines.append(f"  {i:>2}. {step}")
    lines += [
        "",
        f"Status   : {state.get('status')}",
        f"Attempts : {state.get('attempts')}",
        f"Topics   : {state.get('topics')}",
        "",
        "Final answer:",
        state.get("final_answer", ""),
        "",
    ]
    return "\n".join(lines)


def format_update(node: str, update: dict) -> str:
    notes = update.get("trace") or []
    return f"[{node:<9}] " + (notes[-1] if notes else "")
