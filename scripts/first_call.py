"""Connection check + first API call (from the Ollama connection guide)."""
from fde_llm import chat_raw, wait_for_server, MODEL


def main():
    wait_for_server()
    print(f"Model: {MODEL}")
    r = chat_raw("In two sentences, what is a Large Language Model?", temperature=0.2)
    print(r["message"]["content"])
    print(f"\nPrompt tokens: {r['prompt_eval_count']} | Output tokens: {r['eval_count']}")


if __name__ == "__main__":
    main()
