"""Task 2: same prompt at different temperatures."""
import pandas as pd
from fde_llm import ask, wait_for_server, save_df

PROMPT = "Write a one-line slogan for a filter coffee shop in Chennai."


def main():
    wait_for_server()
    rows = []
    for temp in [0.0, 0.7, 1.5]:
        outs = [ask(PROMPT, temperature=temp, max_tokens=40) for _ in range(3)]
        rows.append({"temperature": temp, "unique_outputs(of 3)": len(set(outs)),
                     "samples": " || ".join(outs)})
    df = pd.DataFrame(rows)
    pd.set_option("display.max_colwidth", 300)
    print(df.to_string(index=False))
    save_df("temperature_comparison", df)


if __name__ == "__main__":
    main()
