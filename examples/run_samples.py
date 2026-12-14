"""Generate sample outputs.

  python -m examples.run_samples --provider ollama                # real local model
  python -m examples.run_samples --provider openai --model gpt-4o-mini
  python -m examples.run_samples --provider anthropic
  python -m examples.run_samples --provider mock                  # offline, scripted (shows retry)

Writes outputs/sample_outputs_<provider>.json. All inputs are fictional.
"""
import argparse
import json
from pathlib import Path

from llm_connector import StructuredOutputError, get_connector
from llm_connector.providers import MockProvider
from llm_connector.connector import LLMConnector
from llm_connector.schemas import MeetingNotes, SentimentResult, SupportTicket

CASES = [
    ("support_ticket", SupportTicket,
     "Extract the support ticket from this message:\n"
     "Hi, this is Priya from Acme Corp. Our payment gateway has been down for 3 hours "
     "and customers can't check out. Please fix ASAP, a human please!"),
    ("sentiment", SentimentResult,
     "Analyse the sentiment of this review:\n"
     "The delivery was late, but the product quality is outstanding and support was kind."),
    ("meeting_notes", MeetingNotes,
     "Summarise the meeting and list action items:\n"
     "Ravi will update the API docs by Friday. Meena to review the pull request tomorrow. "
     "We agreed to postpone the launch by one week because testing is incomplete."),
]

# Scripted replies for --provider mock (second case fails once, third is wrapped in chatter)
MOCK_SCRIPT = {
    "support_ticket": ['{"customer_name":"Priya","category":"technical","priority":"high",'
                       '"issue_summary":"Payment gateway down for 3 hours; checkout failing.",'
                       '"needs_human":true}'],
    "sentiment": ['{"label":"very positive","confidence":1.7,"key_phrases":["outstanding"]}',
                  '{"label":"mixed","confidence":0.82,"key_phrases":["late delivery",'
                  '"outstanding quality","kind support"]}'],
    "meeting_notes": ['Sure! Here is the JSON:\n```json\n{"summary":"Launch postponed one week '
                      'due to incomplete testing.","action_items":[{"owner":"Ravi","task":'
                      '"Update API docs","due":"Friday"},{"owner":"Meena","task":'
                      '"Review pull request","due":"tomorrow"}]}\n```'],
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--provider", default=None, help="ollama | openai | anthropic | mock")
    ap.add_argument("--model", default=None)
    args = ap.parse_args()

    results = []
    for name, schema, prompt in CASES:
        if args.provider == "mock":
            conn = LLMConnector(MockProvider(MOCK_SCRIPT[name]), sleep=lambda s: None)
        else:
            kw = {"model": args.model} if args.model else {}
            conn = get_connector(args.provider, **kw)
        print(f"\n=== {name} ===")
        try:
            r = conn.generate_with_meta(prompt, schema)
            print(r.data.model_dump_json(indent=2))
            print(f"[{r.provider}/{r.model}] attempts={len(r.attempts)} retries={r.retries_used}")
            results.append({
                "case": name, "provider": r.provider, "model": r.model, "prompt": prompt,
                "status": "ok", "retries_used": r.retries_used,
                "attempt_log": [{"n": a.number, "error": a.error} for a in r.attempts],
                "output": json.loads(r.data.model_dump_json()),
                "input_tokens": r.input_tokens, "output_tokens": r.output_tokens})
        except StructuredOutputError as e:
            print("FAILED:", e)
            results.append({"case": name, "status": "failed", "error": str(e),
                            "attempt_log": [{"n": a.number, "error": a.error} for a in e.attempts]})

    out = Path(__file__).resolve().parent.parent / "outputs"
    out.mkdir(exist_ok=True)
    label = args.provider or "default"
    path = out / f"sample_outputs_{label}.json"
    path.write_text(json.dumps(results, indent=2, ensure_ascii=False))
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
