"""
Episode 11: sessions, resume, and fork.

The Messages API does not remember earlier calls. Each request must carry the
whole history. A "session" here is that history, saved to a JSON file, so you
can resume it later or fork it into a second path.
"""

import copy
import datetime
import json
import os
import uuid

MODEL = "claude-opus-5-5"
MAX_STEPS = 5

ORDERS = {
    "A1001": {"status": "shipped", "amount": 1200},
    "A1002": {"status": "delivered", "amount": 450},
}


def get_order(order_id):
    order = ORDERS.get(order_id)
    if order is None:
        raise ValueError(f"Order {order_id} was not found. Order ids look like A1001.")
    return f"status={order['status']}, amount={order['amount']}"


HANDLERS = {"get_order": get_order}
TOOLS = [{
    "name": "get_order",
    "description": "Return the status and amount of one order. Use it when a customer asks about an order. It does not change anything.",
    "input_schema": {
        "type": "object",
        "properties": {"order_id": {"type": "string", "description": "An order id such as A1001."}},
        "required": ["order_id"],
        "additionalProperties": False,
    },
}]


# ---- saving and loading ----------------------------------------------------

def to_plain(value):
    """Turn API objects (or test objects) into plain dicts and lists, so they can be saved as JSON."""
    if isinstance(value, list):
        return [to_plain(v) for v in value]
    if isinstance(value, dict):
        return {k: to_plain(v) for k, v in value.items()}
    if hasattr(value, "model_dump"):
        return to_plain(value.model_dump(exclude_none=True))
    if hasattr(value, "__dict__"):
        return {k: to_plain(v) for k, v in vars(value).items() if not k.startswith("_")}
    return value


def new_session(name):
    return {
        "id": uuid.uuid4().hex[:8],
        "name": name,
        "parent": None,
        "created": datetime.datetime.now().isoformat(timespec="seconds"),
        "messages": [],
    }


def save_session(session, folder):
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{session['id']}.json")
    with open(path, "w", encoding="utf-8") as f:
        json.dump(session, f, indent=2)
    return path


def load_session(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def fork_session(session, name):
    """Copy a session into a new one. The original is not changed."""
    forked = copy.deepcopy(session)
    forked["id"] = uuid.uuid4().hex[:8]
    forked["name"] = name
    forked["parent"] = session["id"]
    return forked


# ---- checks before resuming ----------------------------------------------------

def check_session(session):
    """Return a list of problems. An empty list means the session can be resumed."""
    problems = []
    messages = session["messages"]
    for i, message in enumerate(messages):
        content = message["content"]
        if message["role"] == "assistant" and isinstance(content, list):
            tool_ids = [b["id"] for b in content if b.get("type") == "tool_use"]
            if not tool_ids:
                continue
            if i + 1 >= len(messages):
                problems.append(f"message {i}: tool request has no result (session was stopped mid-step)")
                continue
            answered = {b.get("tool_use_id") for b in messages[i + 1]["content"]
                        if isinstance(b, dict) and b.get("type") == "tool_result"}
            for tool_id in tool_ids:
                if tool_id not in answered:
                    problems.append(f"message {i}: tool request {tool_id} has no matching result")
    return problems


# ---- one turn of conversation ----------------------------------------------------

def run_turn(client, session, user_text, log=print):
    """Add one user message, run the loop until Claude answers, and update the session."""
    session["messages"].append({"role": "user", "content": user_text})

    for step in range(1, MAX_STEPS + 1):
        response = client.messages.create(model=MODEL, max_tokens=1024, tools=TOOLS,
                                          messages=session["messages"])
        session["messages"].append({"role": "assistant", "content": to_plain(response.content)})
        log(f"  step {step}: stop_reason = {response.stop_reason}")

        if response.stop_reason != "tool_use":
            return "".join(b.text for b in response.content if b.type == "text")

        results = []
        for block in response.content:
            if block.type != "tool_use":
                continue
            try:
                output = HANDLERS[block.name](**block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id, "content": output})
                log(f"    ran {block.name}{block.input} -> {output}")
            except Exception as exc:
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": str(exc), "is_error": True})
                log(f"    {block.name} failed: {exc}")
        session["messages"].append({"role": "user", "content": results})

    return f"Stopped: the step limit of {MAX_STEPS} was reached."
