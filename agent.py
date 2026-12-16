"""
Day 6 - Context Engineering for AI Agents
A small support agent that assembles the right context before answering.

Pipeline per turn:
  1. Memory      -> resolve follow-ups ("what about express?") using recent turns
  2. Routing     -> tool call (order lookup) or knowledge-base retrieval
  3. Retrieval   -> BM25 over section-level chunks
  4. Optimization-> threshold, dedupe, token budget, ordered context
  5. Generation  -> Claude if ANTHROPIC_API_KEY is set, else extractive fallback
Runs with the standard library only.
"""
import math
import os
import re
import sys
from collections import Counter, deque
from pathlib import Path

STOPWORDS = set("""a an the is are was were be been to of in on for and or if it its this that these those
i you we they my your our can do does did how what when where which who whom will would should about
with from at by as not no me us there so than then also any have has had
why got get please help item items""".split())  # last line: domain stopwords (too generic to discriminate)

# ---------------------------------------------------------------- 1. Knowledge
QUERY_SYNONYMS = {"return": "refund", "money": "refund"}   # applied to the user's query only, never to documents


def stem(w):
    """Very light stemmer so 'locked' ~ 'lock', 'shipped' ~ 'shipping', 'cards' ~ 'card'."""
    for suf in ("ing", "ed", "es", "s"):
        if len(w) > 4 and w.endswith(suf):
            return w[: -len(suf)]
    return w


def tokenize(text, query=False):
    toks = [stem(w) for w in re.findall(r"[a-z0-9]+", text.lower()) if w not in STOPWORDS]
    return [QUERY_SYNONYMS.get(t, t) for t in toks] if query else toks


def load_chunks(kb_dir):
    """Split every markdown file into one chunk per '## ' section."""
    chunks = []
    for path in sorted(Path(kb_dir).glob("*.md")):
        title, section, buf = path.stem, None, []
        for line in path.read_text().splitlines():
            if line.startswith("# "):
                title = line[2:].strip()
            elif line.startswith("## "):
                if section and buf:
                    chunks.append((title, section, " ".join(buf).strip(), path.name))
                section, buf = line[3:].strip(), []
            elif line.strip():
                buf.append(line.strip())
        if section and buf:
            chunks.append((title, section, " ".join(buf).strip(), path.name))
    return [{"title": t, "section": s, "text": x, "source": f"{f} > {s}"} for t, s, x, f in chunks]


# ---------------------------------------------------------------- 2. Retriever
class BM25:
    def __init__(self, chunks, k1=1.5, b=0.75):
        self.chunks, self.k1, self.b = chunks, k1, b
        # title and section are indexed too: they carry strong topical signal
        self.docs = [tokenize(f"{c['title']} {c['section']} {c['section']} {c['text']}") for c in chunks]
        self.avgdl = sum(map(len, self.docs)) / len(self.docs)
        df = Counter(t for d in self.docs for t in set(d))
        n = len(self.docs)
        self.idf = {t: math.log(1 + (n - f + 0.5) / (f + 0.5)) for t, f in df.items()}

    def search(self, query, k=4):
        q = list(dict.fromkeys(tokenize(query, query=True)))   # dedupe: a repeated term shouldn't count twice
        scored = []
        for chunk, doc in zip(self.chunks, self.docs):
            tf, dl, score = Counter(doc), len(doc), 0.0
            for t in q:
                if t in tf:
                    score += self.idf[t] * tf[t] * (self.k1 + 1) / (tf[t] + self.k1 * (1 - self.b + self.b * dl / self.avgdl))
            scored.append((score, chunk))
        return sorted(scored, key=lambda x: -x[0])[:k]

    def coverage(self, query, chunk):
        """Share of the query's (idf-weighted) terms that the chunk covers.
        Terms unseen in the whole knowledge base count as maximally important,
        so 'Antarctica' or 'France' lowers coverage instead of being ignored."""
        q = set(tokenize(query, query=True))
        if not q:
            return 0.0
        have = set(tokenize(f"{chunk['title']} {chunk['section']} {chunk['text']}"))
        top = max(self.idf.values())
        w = lambda t: self.idf.get(t, top)
        return sum(w(t) for t in q if t in have) / sum(w(t) for t in q)


# ---------------------------------------------------------------- 3. Tools
ORDERS = {  # stand-in for a real orders API / database
    "A1001": {"status": "Shipped", "carrier": "BlueDart", "eta": "2026-12-18", "total_usd": 42.50},
    "A1002": {"status": "Delivered", "carrier": "FedEx", "eta": "2026-12-10", "total_usd": 120.00},
    "A1003": {"status": "Processing", "carrier": None, "eta": "2026-12-22", "total_usd": 19.99},
}


def order_status_tool(order_id):
    o = ORDERS.get(order_id.upper())
    if not o:
        return None
    return f"Order {order_id.upper()}: status={o['status']}, carrier={o['carrier'] or 'not assigned'}, ETA={o['eta']}, total=${o['total_usd']:.2f}"


# ---------------------------------------------------------------- 4. Agent
class SupportAgent:
    MIN_SCORE = 1.0          # below this we say "I don't know" instead of guessing
    MIN_COVERAGE = 0.6       # best chunk must cover most of the question's key terms
    TOKEN_BUDGET = 350       # rough cap on retrieved context (words ~ tokens)

    def __init__(self, kb_dir="kb", memory_turns=3, verbose=True):
        self.retriever = BM25(load_chunks(kb_dir))
        self.memory = deque(maxlen=memory_turns)   # short-term memory: (user, assistant)
        self.last_kb_query = None                  # last question answered from the knowledge base
        self.verbose = verbose
        self.llm = self._init_llm()

    # -- memory ---------------------------------------------------------
    def _resolve_followup(self, query):
        """Short or pronoun-heavy queries borrow keywords from the last user turn."""
        cue = re.search(r"^(and|what about|how about|what if|also)\b|\b(it|that|those|them|this|they)\b", query.lower())
        if self.last_kb_query and cue:
            return f"{query} {self.last_kb_query}"
        return query

    # -- context optimization -------------------------------------------
    def _build_context(self, hits):
        kept, used = [], 0
        for score, c in hits:
            if score < self.MIN_SCORE:
                continue                           # drop weak matches (noise)
            if kept and score < 0.35 * kept[0][0]:
                continue                           # drop matches far weaker than the best one
            cost = len(c["text"].split())
            if used + cost > self.TOKEN_BUDGET:
                break                              # respect the budget
            kept.append((score, c))
            used += cost
        return kept, used

    # -- generation -----------------------------------------------------
    def _init_llm(self):
        if not os.getenv("ANTHROPIC_API_KEY"):
            return None
        try:
            import anthropic
            return anthropic.Anthropic()
        except ImportError:
            return None

    def _generate(self, question, context):
        if self.llm:
            history = "\n".join(f"User: {u}\nAgent: {a}" for u, a in self.memory)
            ctx = "\n\n".join(f"[{c['source']}]\n{c['text']}" for _, c in context)
            prompt = (f"Answer the question using ONLY the context. Cite sources in brackets. "
                      f"If the context is insufficient, say so.\n\n<history>\n{history}\n</history>\n\n"
                      f"<context>\n{ctx}\n</context>\n\nQuestion: {question}")
            msg = self.llm.messages.create(model=os.getenv("CLAUDE_MODEL", "claude-sonnet-4-5"),
                                           max_tokens=400, messages=[{"role": "user", "content": prompt}])
            return msg.content[0].text
        # extractive fallback: best sentences from the best chunk(s), no API needed
        q = set(tokenize(question, query=True))
        best = context[0][1]                      # answer from the best chunk only; no cross-chunk mixing
        sents = re.split(r"(?<=[.!?])\s+", best["text"])
        scored = [len(q & set(tokenize(s))) for s in sents]
        cutoff = max(1, 0.7 * max(scored))
        return " ".join(s for s, n in zip(sents, scored) if n >= cutoff)   # keep original order

    # -- main loop ------------------------------------------------------
    def ask(self, user_query):
        trace = []
        m = re.search(r"\b([Aa]\d{4})\b", user_query)
        if m and re.search(r"order|track|status|where", user_query, re.I):
            trace.append("route=TOOL order_status")
            result = order_status_tool(m.group(1))
            answer = result or f"I couldn't find order {m.group(1).upper()}. Please double-check the ID."
            sources = ["tool:order_status"]
        else:
            query = self._resolve_followup(user_query)
            query = re.sub(r"\bhow long\b", "days", query, flags=re.I)   # duration questions -> 'days'
            if query != user_query:
                trace.append(f"query rewritten (memory / intent) -> '{query}'")
            hits = self.retriever.search(query)
            context, used = self._build_context(hits)
            trace.append("retrieved: " + ", ".join(f"{c['source']} ({s:.2f})" for s, c in hits[:3]))
            cov = self.retriever.coverage(query, hits[0][1])
            trace.append(f"context kept: {len(context)}/{len(hits)} chunks, ~{used} words; query coverage {cov:.2f}")
            if cov < self.MIN_COVERAGE:
                context = []                       # grounding gate: the KB doesn't really cover this question
            if context:
                self.last_kb_query = user_query
            if not context:
                answer = "I don't have that information in my knowledge base. I can connect you to a human agent."
                sources = []
            else:
                answer = self._generate(user_query, context)
                sources = [c["source"] for _, c in context]
        self.memory.append((user_query, answer))
        if self.verbose:
            print(f"\nUSER : {user_query}")
            for t in trace:
                print(f"  [trace] {t}")
            print(f"AGENT: {answer}")
            if sources:
                print(f"  [sources] {'; '.join(sources)}")
        return answer


if __name__ == "__main__":
    agent = SupportAgent(kb_dir=Path(__file__).parent / "kb")
    if len(sys.argv) > 1:
        agent.ask(" ".join(sys.argv[1:]))
    elif sys.stdin.isatty():
        print("Support agent ready. Ctrl-C to quit.")
        while True:
            agent.ask(input("\nYou: "))
    else:
        for line in sys.stdin:
            if line.strip():
                agent.ask(line.strip())
