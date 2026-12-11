"""Run every exercise in order. Usage: python -m scripts.run_all"""
from scripts import (first_call, token_counting, temperature_comparison,
                     prompt_refinement, hallucination_test, rag_demo, tool_agent)

STEPS = [first_call, token_counting, temperature_comparison, prompt_refinement,
         hallucination_test, rag_demo, tool_agent]

if __name__ == "__main__":
    for step in STEPS:
        print(f"\n{'=' * 70}\n{step.__name__}\n{'=' * 70}")
        step.main()
