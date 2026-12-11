"""Task 3: vague -> specific -> structured prompt."""
import pandas as pd
from fde_llm import ask, wait_for_server, save_df

V1 = "Write about our product."
V2 = "Write a product description for a noise-cancelling headphone for students."
V3 = ("ROLE: You are a copywriter.\n"
      "TASK: Write a product description for noise-cancelling headphones.\n"
      "AUDIENCE: college students in India.\n"
      "FORMAT: Headline (max 8 words) + 3 bullet points (max 12 words each).\n"
      "TONE: Friendly, no exaggeration.")


def main():
    wait_for_server()
    rows = []
    for name, prompt in [("v1 vague", V1), ("v2 specific", V2), ("v3 structured", V3)]:
        out = ask(prompt, temperature=0.3, max_tokens=200)
        rows.append({"version": name, "words": len(out.split()), "output": out})
        print(f"----- {name} ({len(out.split())} words) -----\n{out}\n")
    save_df("prompt_refinement", pd.DataFrame(rows))


if __name__ == "__main__":
    main()
