"""Tool calling + a minimal agent loop (fake order data, safe calculator)."""
import re
from fde_llm import chat_raw, wait_for_server

ORDERS = {"A101": "Shipped, arriving 12 Dec", "A102": "Processing", "A103": "Delivered on 3 Dec"}


def calculate(expression: str):
    if not re.fullmatch(r"[0-9+\-*/().% ]+", expression):
        return "Error: only basic arithmetic allowed"
    try:
        return str(eval(expression, {"__builtins__": {}}, {}))
    except Exception as e:
        return f"Error: {e}"


def lookup_order(order_id: str):
    return ORDERS.get(order_id.upper(), "Order not found")


FUNCS = {"calculate": calculate, "lookup_order": lookup_order}
TOOLS = [
    {"type": "function", "function": {
        "name": "calculate", "description": "Evaluate a basic arithmetic expression",
        "parameters": {"type": "object", "properties": {"expression": {"type": "string"}},
                       "required": ["expression"]}}},
    {"type": "function", "function": {
        "name": "lookup_order", "description": "Get the status of a customer order by its ID",
        "parameters": {"type": "object", "properties": {"order_id": {"type": "string"}},
                       "required": ["order_id"]}}},
]


def agent(user_msg, max_steps=5):
    messages = [{"role": "system", "content": "You are a helpful assistant. Use tools when needed."},
                {"role": "user", "content": user_msg}]
    for step in range(max_steps):
        msg = chat_raw(messages=messages, tools=TOOLS, temperature=0, max_tokens=300)["message"]
        messages.append(msg)
        calls = msg.get("tool_calls")
        if not calls:
            return msg["content"].strip()
        for c in calls:
            name, args = c["function"]["name"], c["function"]["arguments"]
            out = FUNCS[name](**args)
            print(f"  [step {step+1}] model called {name}({args}) -> {out}")
            messages.append({"role": "tool", "tool_name": name, "content": str(out)})
    return "Stopped: max steps reached"


def main():
    wait_for_server()
    print("Final:", agent("What is the status of order A101?"))
    print("Final:", agent("What is (1250 * 18) / 100 ?"))


if __name__ == "__main__":
    main()
