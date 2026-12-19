"""Ask the agent a question (or chat interactively).

  python -m examples.run_agent "How do I authenticate API requests?" --trace
  python -m examples.run_agent                      # interactive chat, remembers earlier turns
Requires a running Ollama server (see README).
"""
from examples._common import common_args, make_agent


def main():
    ap = common_args(__doc__)
    ap.add_argument("question", nargs="?")
    ap.add_argument("--trace", action="store_true", help="print every step (thought, action, observation)")
    args = ap.parse_args()
    agent, _, _ = make_agent(args)

    def ask(q):
        state = agent.run(q)
        print("\n" + (state.pretty() if args.trace else f"{state.answer}\n\nsources: {state.sources}"
              f"\n[{state.status} | tools={dict(state.tools_used)} | {state.latency_s:.1f}s]") + "\n")

    if args.question:
        ask(args.question)
        return
    print("Zentrix agent. Type a question, 'reset' to clear memory, 'quit' to exit.")
    while True:
        q = input("you> ").strip()
        if q in ("quit", "exit"):
            break
        if q == "reset":
            agent.reset()
            continue
        if q:
            ask(q)


if __name__ == "__main__":
    main()
