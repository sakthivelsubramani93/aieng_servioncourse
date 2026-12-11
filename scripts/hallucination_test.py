"""Task 4: ungrounded vs grounded answers (fictional company, no real data)."""
import pandas as pd
from fde_llm import ask, wait_for_server, save_df

QUESTIONS = [
    "What is the refund window for Zentrix Pro subscriptions?",
    "Who is the CTO of Zentrix Labs?",
]
CONTEXT = ("Zentrix Labs refund policy: Zentrix Pro subscriptions can be refunded within "
           "14 days of purchase. Contact billing@zentrix.example for refund requests.")


def main():
    wait_for_server()
    rows = []
    for q in QUESTIONS:
        ungrounded = ask(q, temperature=0.7, max_tokens=80)
        grounded = ask("Answer ONLY from the context. If missing, say exactly: I don't know.\n\n"
                       f"Context: {CONTEXT}\n\nQuestion: {q}", temperature=0, max_tokens=60)
        rows.append({"question": q, "ungrounded (may hallucinate)": ungrounded, "grounded": grounded})
    df = pd.DataFrame(rows)
    for _, r in df.iterrows():
        print(f"Q: {r['question']}\n  UNGROUNDED: {r['ungrounded (may hallucinate)']}\n  GROUNDED  : {r['grounded']}\n")
    save_df("hallucination_test", df)


if __name__ == "__main__":
    main()
