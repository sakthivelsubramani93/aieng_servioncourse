"""Source display: turn an /ask result into text a person can read and verify. One renderer, used by the CLI, the notebook
and the web page, so every surface shows sources the same way."""


def _where(c: dict) -> str:
    bits = [c["file"]]
    if c.get("page"):
        bits.append(f"page {c['page']}")
    if c.get("section"):
        bits.append(f"section \"{c['section']}\"")
    return ", ".join(bits)


def _meta(c: dict) -> str:
    bits = [c.get("doc_type"), c.get("department"), f"updated {c['updated']}" if c.get("updated") else None]
    return " | ".join(b for b in bits if b)


def render_markdown(r: dict) -> str:
    if r["status"] == "no_answer":
        n = r["no_answer"]
        lines = [f"**No answer** ({n['reason']})", "", n["message"]]
        if n["closest_topics"]:
            lines += ["", "Closest topics (not answers):"] + [f"- {_where(t)}" for t in n["closest_topics"]]
        return "\n".join(lines)
    lines = [f"**Answer** (confidence: {r['confidence']})", "", r["answer"], "", "**Sources**"]
    for s in r["sources"]:
        lines.append(f"[{s['ref']}] {_where(s)}" + (f"  _({_meta(s)})_" if _meta(s) else ""))
        if s.get("evidence"):
            lines.append(f"    > {s['evidence']}")
    if r["fallbacks_used"]:
        lines += ["", f"_Fallbacks used: {', '.join(r['fallbacks_used'])}_"]
    if not r["grounding"]["passed"]:
        lines += ["", "_Warning: some statements could not be verified against the sources._"]
    return "\n".join(lines)


def render_text(r: dict) -> str:
    """Plain-text version for terminals: same content, no markdown markers."""
    import re
    t = render_markdown(r).replace("**", "").replace("  _(", "  (").replace(")_", ")")
    return re.sub(r"(?m)^_(.*)_$", r"\1", t)
