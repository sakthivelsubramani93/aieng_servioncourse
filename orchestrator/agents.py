"""The three stage agents + reviewer. Rule-based and deterministic (no LLM key in the sandbox).
Each takes the shared state (read-only dict) and returns a PARTIAL state update.
Swap any of them for an LLM call as long as the return shape stays the same."""
from __future__ import annotations
import re
from .retrieval import DocIndex, tokenize

_INDEX = None
def index() -> DocIndex:
    global _INDEX
    if _INDEX is None:
        _INDEX = DocIndex()
    return _INDEX

DOMAINS = {
    "security":   ["password", "mfa", "multi-factor", "laptop", "encrypt", "phishing", "vpn", "security", "device", "lost", "hardware", "misplac"],
    "data":       ["customer data", "personal data", "retention", "deletion", "gdpr", "breach", "export", "subprocessor", "privacy"],
    "incident":   ["incident", "outage", "on-call", "escalat", "postmortem", "severity", "status page", "pager"],
    "expenses":   ["expense", "travel", "reimburse", "receipt", "per diem", "hotel", "flight"],
    "onboarding": ["onboard", "new hire", "new employee", "first week", "buddy", "30-60-90"],
    "support":    ["refund", "ticket", "support", "sla", "credit", "uptime", "helpdesk", "customer request"],
}
SYNONYMS = {"misplace": "lost", "misplacing": "lost", "misplaced": "lost", "hardware": "laptop device", "react": "acknowledge escalate",
            "outage": "incident severity", "staff": "employee", "welcome": "onboarding buddy", "refund": "refunds cancellation",
            "money": "expense reimbursement", "spend": "expense", "leak": "breach", "hack": "breach security"}
OBJ_VERBS = r"(build|create|design|set up|setup|define|automate|ensure|implement|reduce|improve|handle|track|enforce|notify|report|provide|launch|document|comply)"


def analyze_requirements(state: dict) -> dict:
    text = state["request"].strip()
    if len(text) < 15:
        raise ValueError("request too short to analyse")
    sents = [s.strip() for s in re.split(r"(?<=[.!?])\s+|\n+|;\s+", text) if s.strip()]
    objectives = [s.rstrip(".") for s in sents if re.search(OBJ_VERBS, s, re.I)] or [sents[0].rstrip(".")]
    low = text.lower()
    domains = [d for d, kws in DOMAINS.items() if any(k in low for k in kws)]
    constraints = [s.rstrip(".") for s in sents if re.search(r"\b(must|should|within|at least|no more than|deadline|budget|\d+\s*(day|hour|minute|usd|%))", s, re.I)]
    spec = {
        "summary": sents[0][:140],
        "objectives": [{"id": f"O{i+1}", "text": o} for i, o in enumerate(objectives[:6])],
        "constraints": constraints[:6],
        "domains": domains,
        "needs_retrieval": bool(domains),
        "open_questions": [] if domains else ["Which business area (security, data, incident, expenses, onboarding, support) does this concern?"],
    }
    return {"spec": spec}


def retrieve_knowledge(state: dict) -> dict:
    lim, spec = state["limits"], state["spec"]
    rnd = state["attempts"].get("retrieve", 0)       # 0 on the first pass
    uncovered = state.get("refine_targets", [])
    objs = [o for o in spec["objectives"] if rnd == 0 or o["id"] in uncovered]
    ev = {e["id"]: e for e in state.get("evidence", [])}
    for o in objs:
        q = o["text"]
        own = set(tokenize(o["text"]))
        if rnd > 0:   # refinement: add synonyms + domain words to widen the query
            syn = " ".join(SYNONYMS[w] for w in own if w in SYNONYMS)
            q += " " + syn + " " + " ".join(spec["domains"])
            own |= set(tokenize(syn))
        for h in index().search(q, lim.top_k):
            # relevance guard: a widened query must not "ground" an objective through domain words alone
            if h["score"] < lim.min_score or not (own & set(tokenize(h["text"]))):
                continue
            eid = f"{h['doc']}#{h['section']}"
            e = ev.setdefault(eid, {"id": eid, "doc": h["doc"], "section": h["section"], "text": h["text"], "score": h["score"], "for": []})
            e["score"] = max(e["score"], h["score"])
            if o["id"] not in e["for"]:
                e["for"].append(o["id"])
    return {"evidence": sorted(ev.values(), key=lambda e: -e["score"])}


def fallback_retrieve(state: dict) -> dict:
    """Degraded path if retrieval keeps failing: no evidence, but the run still ends with a labelled result."""
    prior = state.get("evidence") or []
    return {"evidence": prior, "degraded": not prior}


def design_solution(state: dict) -> dict:
    spec, ev = state["spec"], state.get("evidence", [])
    recs = []
    for o in spec["objectives"]:
        sup = [e for e in ev if o["id"] in e["for"]]
        if sup:
            steps = [f"Apply rule from {e['doc']} / {e['section']}: {e['text'][:170].rstrip()}{'...' if len(e['text']) > 170 else ''}" for e in sup[:2]]
            recs.append({"objective": o["id"], "recommendation": f"Implement '{o['text']}' by following the documented policy.",
                         "steps": steps, "references": [e["id"] for e in sup[:2]], "grounded": True})
        else:
            recs.append({"objective": o["id"], "recommendation": f"No supporting document found for '{o['text']}'. Treat as an assumption and confirm with the owner before building.",
                         "steps": [], "references": [], "grounded": False})
    risks = [f"Constraint to verify: {c}" for c in spec["constraints"]]
    return {"design": {"recommendations": recs, "risks": risks}}


def review_design(state: dict) -> dict:
    d = state["design"]
    uncovered = [r["objective"] for r in d["recommendations"] if not r["grounded"]]
    ev_ids = {e["id"] for e in state.get("evidence", [])}
    bad_refs = [x for r in d["recommendations"] for x in r["references"] if x not in ev_ids]
    return {"review": {"ok": not uncovered and not bad_refs, "uncovered": uncovered, "bad_refs": bad_refs}}
