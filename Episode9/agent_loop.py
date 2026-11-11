"""
Episode 9: the agentic loop.

This file holds the loop and the tools. The two demo files import it:
  demo9_offline.py  runs with a scripted model, so it needs no API key.
  demo9_live.py     runs with the real Claude API, so it needs an API key.
"""

MODEL = "claude-haiku-4-5"
MAX_STEPS = 6  # the most model calls the loop will make before it stops

# Fake order data for the demo. A real system would call a database.
ORDERS = {
    "A1001": {"status": "shipped", "amount": 1200},
    "A1002": {"status": "delivered", "amount": 450},
}


# ---- tools the model can ask for --------------------------------------------

def get_order(order_id):
    """Read-only tool. Safe to run without asking anyone."""
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"Order {order_id} was not found. Order ids look like A1001.")
    return f"status={order['status']}, amount={order['amount']}"


def refund_order(order_id):
    """Changes money. The loop asks a person before this tool runs."""
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"Order {order_id} was not found, so no refund was made.")
    return f"refund of {order['amount']} started for order {order_id}"


HANDLERS = {"get_order": get_order, "refund_order": refund_order}

# Tools that need a person to approve each call.
NEEDS_APPROVAL = {"refund_order"}

TOOLS = [
    {
        "name": "get_order",
        "description": "Return the status and amount of one order. Use it when a customer asks about an order. It does not change anything.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "An order id such as A1001."}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
    {
        "name": "refund_order",
        "description": "Start a refund for one order. Use it only when a customer asks for money back. It changes money, so a person must approve it first.",
        "input_schema": {
            "type": "object",
            "properties": {"order_id": {"type": "string", "description": "The order to refund, such as A1002."}},
            "required": ["order_id"],
            "additionalProperties": False,
        },
    },
]


# ---- the loop ------------------------------------------------------------------

def final_text(response):
    return "".join(block.text for block in response.content if block.type == "text")


def run_tool(block, approve, log):
    """Run one tool request. Return a tool_result block, including errors."""
    if block.name not in HANDLERS:
        log(f"    unknown tool {block.name}")
        return {"type": "tool_result", "tool_use_id": block.id,
                "content": f"Error: there is no tool named {block.name}.", "is_error": True}

    if block.name in NEEDS_APPROVAL and not approve(block.name, block.input):
        log(f"    {block.name} was NOT approved, so it did not run")
        return {"type": "tool_result", "tool_use_id": block.id,
                "content": "Error: a person did not approve this action. Tell the customer it is pending approval.",
                "is_error": True}

    try:
        output = HANDLERS[block.name](**block.input)
        log(f"    ran {block.name}{block.input} -> {output}")
        return {"type": "tool_result", "tool_use_id": block.id, "content": output}
    except Exception as exc:  # the error goes back to Claude, so it can recover
        log(f"    {block.name}{block.input} failed: {exc}")
        return {"type": "tool_result", "tool_use_id": block.id, "content": str(exc), "is_error": True}


def run_loop(client, question, approve=lambda name, args: False, log=print, max_steps=MAX_STEPS):
    """The agentic loop. Ask Claude, run any tools it requests, repeat until it finishes."""
    messages = [{"role": "user", "content": question}]

    for step in range(1, max_steps + 1):
        response = client.messages.create(model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages)
        log(f"step {step}: stop_reason = {response.stop_reason}")

        if response.stop_reason == "end_turn":
            return final_text(response)
        if response.stop_reason != "tool_use":
            # max_tokens, refusal, and other reasons stop the loop safely.
            return f"Stopped early: {response.stop_reason}"

        # Keep Claude's request, then answer every tool request in one user message.
        messages.append({"role": "assistant", "content": response.content})
        results = [run_tool(block, approve, log) for block in response.content if block.type == "tool_use"]
        messages.append({"role": "user", "content": results})

    return f"Stopped: the step limit of {max_steps} was reached."
