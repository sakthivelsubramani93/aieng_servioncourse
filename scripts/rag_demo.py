"""Mini RAG pipeline + small evaluation set (fictional policy data)."""
import time
import numpy as np
import pandas as pd
from fde_llm import ask, embed, cosine, wait_for_server, save_df

KB = [
    "Acme Academy leave policy: employees get 24 paid leave days per year, and up to 5 unused days can be carried forward.",
    "Acme Academy working hours are 9:30 AM to 6:30 PM IST, Monday to Friday. Remote work is allowed on Wednesdays.",
    "Acme Academy laptop policy: laptops are refreshed every 3 years. Report damage to IT within 24 hours.",
    "Acme Academy reimbursement: travel bills must be submitted within 15 days through the finance portal.",
    "Acme Academy training: every new FDE completes a 10-day onboarding and must pass the API fundamentals quiz.",
]
TESTS = [
    ("How many paid leave days do employees get?", "24"),
    ("When must travel bills be submitted?", "15 days"),
    ("What are the working hours?", "9:30"),
    ("When is remote work allowed?", "Wednesday"),
    ("What is the CEO's salary?", "don't know"),
]


def build_index():
    return embed(KB)


def retrieve(question, vecs, k=2):
    qv = embed([question])[0]
    scores = [cosine(qv, v) for v in vecs]
    top = np.argsort(scores)[::-1][:k]
    return [(KB[i], round(scores[i], 3)) for i in top]


def rag_answer(question, vecs, k=2):
    hits = retrieve(question, vecs, k)
    context = "\n".join(f"- {t}" for t, _ in hits)
    prompt = ("Answer ONLY using the context below. If the answer is not in the context, "
              f"reply exactly: I don't know.\n\nContext:\n{context}\n\nQuestion: {question}\nAnswer:")
    return ask(prompt, temperature=0, max_tokens=120)


def main():
    wait_for_server()
    vecs = build_index()
    rows = []
    for q, expected in TESTS:
        t0 = time.time()
        ans = rag_answer(q, vecs)
        rows.append({"question": q, "expected_contains": expected, "answer": ans,
                     "pass": expected.lower() in ans.lower(),
                     "latency_s": round(time.time() - t0, 2)})
    df = pd.DataFrame(rows)
    print(df.to_string(index=False))
    print(f"\nAccuracy: {df['pass'].mean():.0%}")
    save_df("rag_eval", df)


if __name__ == "__main__":
    main()
