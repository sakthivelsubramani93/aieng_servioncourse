"""Task 1: token counting across text types."""
import pandas as pd
from fde_llm import save_df

SAMPLES = {
    "English sentence": "Large language models predict the next token.",
    "Long word": "Internationalization",
    "Python code": "def add(a, b):\n    return a + b",
    "Numbers": "1234567890",
    "Tamil": "பெரிய மொழி மாதிரிகள் அடுத்த சொல்லை கணிக்கின்றன",
    "Emoji": "🚀🔥😀",
}


def _counter():
    try:
        import tiktoken
        enc = tiktoken.get_encoding("cl100k_base")
        return (lambda t: len(enc.encode(t))), "tiktoken cl100k_base"
    except Exception as e:  # offline or not installed
        print(f"tiktoken unavailable ({e}); using rough chars/4 estimate")
        return (lambda t: max(1, len(t) // 4)), "chars/4 estimate"


def main():
    count, method = _counter()
    rows = [{"type": n, "chars": len(t), "words": len(t.split()), "tokens": count(t)}
            for n, t in SAMPLES.items()]
    df = pd.DataFrame(rows)
    df["chars/token"] = (df["chars"] / df["tokens"]).round(2)
    print(f"Method: {method}\n")
    print(df.to_string(index=False))
    save_df("token_counting", df)


if __name__ == "__main__":
    main()
