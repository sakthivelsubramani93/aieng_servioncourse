"""NeMo Guardrails adapter. Custom Python actions only, so no LLM or API key is needed."""
from pathlib import Path
from nemoguardrails import Guardrails, RailsConfig
from .rules import input_problem, output_problem

CONFIG = Path(__file__).resolve().parent.parent / "rails_config"

async def input_is_safe(context=None):
    return input_problem((context or {}).get("user_message", "")) is None

async def output_is_safe(context=None):
    return output_problem((context or {}).get("bot_message", "")) is None

class NemoRails:
    def __init__(self):
        self.rails = Guardrails(RailsConfig.from_path(str(CONFIG)), use_iorails=False)
        self.rails.register_action(input_is_safe, "input_is_safe")
        self.rails.register_action(output_is_safe, "output_is_safe")

    def passes(self, user_text, bot_text=None):
        messages = [{"role": "user", "content": user_text}]
        if bot_text is not None:
            messages.append({"role": "assistant", "content": bot_text})
        return self.rails.check(messages).status.value != "blocked"
