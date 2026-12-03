"""
Episode 13: workflows.

A workflow is an order of steps that the code enforces.
Step 1: verify the customer.  Step 2: check the order.  Step 3: refund.
A refund is blocked until both earlier steps are done, whatever the prompt says.
"""

import json

MODEL = "claude-opus-5-5"
MAX_STEPS = 6

CUSTOMERS = {"C1": {"email": "asha@example.com"}}
ORDERS = {
    "A1001": {"customer": "C1", "amount": 300, "status": "delivered"},
    "A1002": {"customer": "C1", "amount": 900, "status": "shipped"},
}


def new_state():
    """The steps done so far. The code keeps this, not the model."""
    return {"verified": False, "checked_orders": set()}


def verify_customer(customer_id, email):
    customer = CUSTOMERS.get(customer_id)
    if customer is None or customer["email"] != email:
        raise ValueError("Verification failed. The customer id and email must match our records.")
    return f"Customer {customer_id} is verified."


def get_order(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"Order {order_id} was not found. Order ids look like A1001.")
    return json.dumps({"order_id": order_id, "status": order["status"], "amount": order["amount"]})


def refund_order(order_id, amount):
    return f"Refund of {amount} started for order {order_id}."


HANDLERS = {"verify_customer": verify_customer, "get_order": get_order, "refund_order": refund_order}

TOOLS = [
    {"name": "verify_customer",
     "description": "Check a customer's id and email against our records. Always the first step before a refund. It changes nothing.",
     "input_schema": {"type": "object", "properties": {"customer_id": {"type": "string"}, "email": {"type": "string"}},
                      "required": ["customer_id", "email"], "additionalProperties": False}},
    {"name": "get_order",
     "description": "Return the status and amount of one order. The second step before a refund. It changes nothing.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string", "description": "An order id such as A1001."}},
                      "required": ["order_id"], "additionalProperties": False}},
    {"name": "refund_order",
     "description": "Start a refund for one order. The last step. Only after the customer is verified and the order is checked.",
     "input_schema": {"type": "object", "properties": {"order_id": {"type": "string"}, "amount": {"type": "integer", "description": "Amount in rupees."}},
                      "required": ["order_id", "amount"], "additionalProperties": False}},
]


def normalize_input(args):
    """Clean the input first: trim and uppercase ids, and make amounts whole numbers."""
    args = dict(args)
    if "order_id" in args:
        args["order_id"] = str(args["order_id"]).strip().upper()
    if "amount" in args:
        args["amount"] = int(round(float(args["amount"])))
    return args


def pre_tool_hook(name, args, state):
    """Enforce the order of steps. Returns (allowed, message)."""
    if name == "refund_order":
        if not state["verified"]:
            return False, "Blocked: step 1 is missing. Call verify_customer first."
        if args["order_id"] not in state["checked_orders"]:
            return False, "Blocked: step 2 is missing. Call get_order for this order first."
    return True, ""


def record_step(name, args, state):
    """Mark a step as done, only after the tool succeeds."""
    if name == "verify_customer":
        state["verified"] = True
    if name == "get_order":
        state["checked_orders"].add(args["order_id"])


def run_case(client, question, state, log=print):
    messages = [{"role": "user", "content": question}]
    for step in range(1, MAX_STEPS + 1):
        response = client.messages.create(model=MODEL, max_tokens=1024, tools=TOOLS, messages=messages)
        log(f"  step {step}: stop_reason = {response.stop_reason}")
        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        messages.append({"role": "assistant", "content": response.content})
        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            args = normalize_input(block.input)
            allowed, message = pre_tool_hook(block.name, args, state)
            if not allowed:
                log(f"    {block.name} stopped by workflow: {message}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": message, "is_error": True})
                continue
            try:
                output = HANDLERS[block.name](**args)
                record_step(block.name, args, state)
                log(f"    ran {block.name}{args} -> {output}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
            except Exception as exc:
                log(f"    {block.name} failed: {exc}")
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": str(exc), "is_error": True})
        messages.append({"role": "user", "content": results})
    return f"Stopped: the step limit of {MAX_STEPS} was reached."


if __name__ == "__main__":
    # Offline walk-through of the three steps. No API key needed.
    state = new_state()
    print("Try a refund before any step:")
    print("  ", pre_tool_hook("refund_order", {"order_id": "A1001", "amount": 300}, state)[1])
    print("Step 1, verify the customer:")
    print("  ", HANDLERS["verify_customer"](customer_id="C1", email="asha@example.com"))
    record_step("verify_customer", {}, state)
    print("Refund before the order is checked:")
    print("  ", pre_tool_hook("refund_order", {"order_id": "A1001", "amount": 300}, state)[1])
    print("Step 2, check the order:")
    print("  ", get_order("A1001"))
    record_step("get_order", {"order_id": "A1001"}, state)
    print("Step 3, refund (now allowed):")
    print("  ", pre_tool_hook("refund_order", {"order_id": "A1001", "amount": 300}, state))
    print()
    print("To run the checks: python3 test13_workflows.py")
