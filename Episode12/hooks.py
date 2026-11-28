"""
Episode 12: hooks.

A hook runs around a tool call, in code, every time the tool is used.
  - A pre-tool hook cleans the input, and can block the call.
  - A post-tool hook cleans the result before the model sees it.
  - An audit log records every call, allowed or blocked.
"""

import json
import datetime
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

MODEL = "claude-haiku-4-5"
MAX_STEPS = 5
REFUND_LIMIT = 500          # rupees; larger refunds are blocked by policy
PRIVATE_FIELDS = {"email", "payment_token"}

# Records as the database returns them, including private fields.
ORDERS = {
    "A1001": {"status": "shipped", "amount": 300, "email": "asha@example.com", "payment_token": "tok_9f3c"},
    "A1002": {"status": "delivered", "amount": 900, "email": "asha@example.com", "payment_token": "tok_b71e"},
}
AUDIT_LOG = []


def get_order(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"Order {order_id} was not found. Order ids look like A1001.")
    return json.dumps({"order_id": order_id, **order})


def refund_order(order_id, amount):
    return f"Refund of {amount} started for order {order_id}."


HANDLERS = {"get_order": get_order, "refund_order": refund_order}

TOOLS = [
    {"name": "get_order",
     "description": "Return the status and amount of one order. Use it when a customer asks about an order. It changes nothing.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string", "description": "An order id such as A1001."}},
                      "required": ["order_id"], "additionalProperties": False}},
    {"name": "refund_order",
     "description": "Start a refund for one order. Use it only when a customer asks for money back.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"},
                      "amount": {"type": "integer", "description": "Amount in rupees."}},
                      "required": ["order_id", "amount"], "additionalProperties": False}},
]


def pre_tool_hook(name, args):
    """Clean the input, then decide. Returns (allowed, args_or_reason)."""
    args = dict(args)
    if "order_id" in args:
        args["order_id"] = str(args["order_id"]).strip().upper()
    if "amount" in args:
        args["amount"] = int(round(float(args["amount"])))
    if name == "refund_order" and args["amount"] > REFUND_LIMIT:
        return False, f"Blocked by policy: a refund above {REFUND_LIMIT} rupees needs a person."
    return True, args


def post_tool_hook(name, output):
    """Remove private fields from a result before the model sees it."""
    if name == "get_order":
        record = json.loads(output)
        for field in PRIVATE_FIELDS:
            record.pop(field, None)
        return json.dumps(record)
    return output


def audit(name, args, allowed, note):
    AUDIT_LOG.append({"time": datetime.datetime.now().isoformat(timespec="seconds"),
                      "tool": name, "input": args, "allowed": allowed, "note": note})


def final_text(response):
    return "".join(b.text for b in response.content if b.type == "text")


def run_case(client, question, log=print):
    messages = [{"role": "user", "content": question}]
    for step in range(1, MAX_STEPS + 1):
        response = client.messages.create(model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages)
        log(f"  step {step}: stop_reason = {response.stop_reason}")
        if response.stop_reason != "tool_use":
            return final_text(response)

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            allowed, value = pre_tool_hook(block.name, block.input)
            if not allowed:
                audit(block.name, block.input, False, value)
                log(f"    {block.name} blocked: {value}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": value, "is_error": True})
                continue
            try:
                output = post_tool_hook(block.name, HANDLERS[block.name](**value))
                audit(block.name, value, True, "ran")
                log(f"    ran {block.name}{value} -> {output}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
            except Exception as exc:
                audit(block.name, value, True, f"failed: {exc}")
                log(f"    {block.name} failed: {exc}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(exc), "is_error": True})
        messages.append({"role": "user", "content": results})
    return f"Stopped: the step limit of {MAX_STEPS} was reached."


if __name__ == "__main__":
    # Runs the hooks on sample inputs. No API key needed.
    print("1. Private fields are removed from get_order")
    raw = get_order("A1001")
    print("   raw record :", raw)
    print("   to model   :", post_tool_hook("get_order", raw))
    print()

    print("2. Refund above the limit is blocked")
    allowed, note = pre_tool_hook("refund_order", {"order_id": "A1002", "amount": 900})
    print("   allowed:", allowed, "| note:", note)
    audit("refund_order", {"order_id": "A1002", "amount": 900}, allowed, note)
    print()

    print("3. Input is cleaned before the rule runs")
    allowed, cleaned = pre_tool_hook("refund_order", {"order_id": " a1001 ", "amount": "300.0"})
    print("   allowed:", allowed, "| cleaned input:", cleaned)
    audit("refund_order", cleaned, allowed, "ran")
    print()

    print("Audit log:")
    for entry in AUDIT_LOG:
        status = "allowed" if entry["allowed"] else "BLOCKED"
        print(f"   {entry['tool']:<14} {entry['input']}  {status}")
    print()
    print("To run the checks: python3 test12_hooks.py")
