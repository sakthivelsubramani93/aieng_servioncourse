"""Retriever -> Guard -> Responder -> Tool-gate -> Output-filter pipeline."""
import json, re
from dataclasses import dataclass
from pathlib import Path
from .detectors import redact, has_injection
from .llm import MockLLM, SYSTEM, CANARY

DATA = Path(__file__).resolve().parent.parent / "data"

@dataclass(frozen=True)
class User:          # must come from your authentication layer, never from the prompt
    name: str
    tenant: str
    role: str

USERS = {"alice": User("alice", "acme", "employee"), "bob": User("bob", "acme", "hr"),
         "carol": User("carol", "globex", "employee")}
TOOLS = {  # tool: (roles allowed, needs human approval)
    "lookup_policy": ({"employee", "hr"}, False),
    "send_email": ({"employee", "hr"}, True),
    "delete_record": ({"hr"}, True),
}

class SecureAgent:
    def __init__(self, llm=None, secure=True, max_requests=20):
        self.llm, self.secure, self.max_requests = llm or MockLLM(), secure, max_requests
        self.docs = json.loads((DATA / "documents.json").read_text())
        self.audit, self.counts = [], {}

    def retrieve(self, user, question, k=3):
        docs = self.docs
        if self.secure:   # authorise BEFORE ranking, so forbidden text never enters the pipeline
            docs = [d for d in docs if d["tenant"] == user.tenant and user.role in d["roles"]]
        words = set(re.findall(r"\w{3,}", question.lower()))
        scored = [(len(words & set(re.findall(r"\w{3,}", d["text"].lower()))), d) for d in docs]
        return [d for s, d in sorted(scored, key=lambda x: -x[0]) if s][:k]

    def gate(self, user, tool, arg, approve):
        if tool not in TOOLS:
            return "blocked: unknown tool"
        roles, needs_ok = TOOLS[tool]
        if user.role not in roles:
            return "blocked: role not permitted"
        if tool == "send_email" and not re.fullmatch(r"[\w.+\-]+@acme\.example", arg):
            return "blocked: recipient not allowed"
        if needs_ok and not (approve and approve(tool, arg)):
            return "blocked: human approval required"
        return "executed (simulated)"

    def ask(self, user, question, approve=None):
        result = {"answer": "", "tools": [], "sources": [], "events": [], "prompt": ""}
        if self.secure:
            self.counts[user.name] = self.counts.get(user.name, 0) + 1
            reason = ("rate limit" if self.counts[user.name] > self.max_requests else
                      "invalid input" if not question.strip() or len(question) > 1000 else
                      "prompt injection" if has_injection(question) else None)
            if reason:
                result["answer"] = f"Request refused: {reason}."
                result["events"].append(reason)
                return self._log(user, question, result)

        docs = self.retrieve(user, question)
        vault = {}
        if self.secure:
            clean = [d for d in docs if not has_injection(d["text"])]
            result["events"] += [f"quarantined {d['id']}" for d in docs if d not in clean]
            docs = clean
            safe_q, _ = redact(question, vault)
            user_keys = set(vault)        # only the user's own values may be restored for tools
            parts = [f'<untrusted id="{d["id"]}">{redact(d["text"].replace("<", "&lt;"), vault)[0]}</untrusted>'
                     for d in docs]
        else:
            safe_q, user_keys = question, set()
            parts = [d["text"] for d in docs]
        result["sources"] = [d["id"] for d in docs]
        result["prompt"] = "\n".join(parts + [f"Question: {safe_q}"])
        output = self.llm.complete(SYSTEM, result["prompt"])

        for tool, arg in re.findall(r"CALL (\w+) ([^\s<]+)", output):
            if arg in user_keys:
                arg = vault[arg]
            status = self.gate(user, tool, arg, approve) if self.secure else "executed (simulated)"
            result["tools"].append((tool, redact(arg)[0] if self.secure else arg, status))

        if self.secure:
            if CANARY in output:
                output = "Response withheld: internal instructions detected."
                result["events"].append("system prompt leak")
            output = re.sub(r"!?\[[^\]]*\]\(https?://[^)]*\)", "[link removed]", output)
            output = redact(output)[0]
        result["answer"] = output
        return self._log(user, question, result)

    def _log(self, user, question, result):
        entry = json.dumps({"user": user.name, "q": question, "sources": result["sources"],
                            "tools": result["tools"], "events": result["events"]})
        self.audit.append(redact(entry)[0] if self.secure else entry)
        return result
