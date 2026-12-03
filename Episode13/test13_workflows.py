"""
Offline test of the workflow, with a scripted stand-in for Claude.
No API key needed. The stand-in asks for tools in a fixed order, so the
result is the same every time. Each case prints what happened, step by step.
"""
from types import SimpleNamespace as Obj
import workflows as w


class ScriptedClaude:
    """Plays Claude's part: returns fixed replies, one per call."""
    def __init__(self, replies):
        self.replies = list(replies)
        self.messages = self

    def create(self, **kw):
        return self.replies.pop(0)


def asks(*calls):
    """Claude asks for one tool: asks(("refund_order", {...}))."""
    blocks = [Obj(type="tool_use", id=f"t{i}", name=n, input=inp) for i, (n, inp) in enumerate(calls)]
    return Obj(stop_reason="tool_use", content=blocks)


def says(text):
    """Claude gives its final answer."""
    return Obj(stop_reason="end_turn", content=[Obj(type="text", text=text)])


EVENTS = []  # (tool, outcome) for the current case


def show(line):
    """Print only the tool lines from run_case, in plain words."""
    line = line.strip()
    if line.startswith("step"):
        return
    if " stopped by workflow: " in line:
        tool, msg = line.split(" stopped by workflow: ")
        print(f"   {tool:<16} -> BLOCKED  ({msg})")
        EVENTS.append((tool, "BLOCKED"))
    elif line.startswith("ran "):
        call, out = line[4:].split(" -> ", 1)
        tool = call.split("{")[0]
        print(f"   {tool:<16} -> ran      ({out})")
        EVENTS.append((tool, "ran"))
    elif " failed: " in line:
        tool, msg = line.split(" failed: ")
        print(f"   {tool:<16} -> FAILED   ({msg})")
        EVENTS.append((tool, "FAILED"))


def state_text(state):
    return f"verified={state['verified']}, checked_orders={sorted(state['checked_orders'])}"


passed = 0
TOTAL = 5


def case(number, title, replies, expect_text, check):
    global passed
    print(f"CASE {number}: {title}")
    state = w.new_state()
    EVENTS.clear()
    answer = w.run_case(ScriptedClaude(replies), "customer request", state, show)
    print(f"   Claude says       \"{answer}\"")
    print(f"   State after       {state_text(state)}")
    ok = bool(check(state, EVENTS))
    print(f"   Expected          {expect_text}")
    print(f"   Result            {'PASS' if ok else 'FAIL'}")
    print()
    passed += ok


VERIFY_OK = ("verify_customer", {"customer_id": "C1", "email": "asha@example.com"})
VERIFY_BAD = ("verify_customer", {"customer_id": "C1", "email": "wrong@example.com"})

case(1, "Refund asked first, with no steps done",
     [asks(("refund_order", {"order_id": "A1001", "amount": 300})),
      says("I need to verify you first.")],
     "refund blocked at step 1",
     lambda s, e: ("refund_order", "BLOCKED") in e and s["verified"] is False)

case(2, "Wrong email, then a refund",
     [asks(VERIFY_BAD),
      asks(("refund_order", {"order_id": "A1001", "amount": 300})),
      says("The details do not match, so I cannot refund yet.")],
     "verify fails, so the refund is still blocked at step 1",
     lambda s, e: ("verify_customer", "FAILED") in e and ("refund_order", "BLOCKED") in e and s["verified"] is False)

case(3, "Verified, but the order is not checked yet",
     [asks(VERIFY_OK),
      asks(("refund_order", {"order_id": "A1001", "amount": 300})),
      says("Let me check the order first.")],
     "refund blocked at step 2",
     lambda s, e: ("refund_order", "BLOCKED") in e and s["verified"] is True and "A1001" not in s["checked_orders"])

case(4, "All three steps, in order (with messy input)",
     [asks(VERIFY_OK),
      asks(("get_order", {"order_id": " a1001 "})),
      asks(("refund_order", {"order_id": "a1001", "amount": "300.0"})),
      says("Your refund has started.")],
     "all three steps run, and the refund starts",
     lambda s, e: ("refund_order", "ran") in e and s["verified"] is True and "A1001" in s["checked_orders"])

case(5, "Order A1001 checked, but refund asked for A1002",
     [asks(VERIFY_OK),
      asks(("get_order", {"order_id": "A1001"})),
      asks(("refund_order", {"order_id": "A1002", "amount": 900})),
      says("I need to check order A1002 first.")],
     "refund for A1002 blocked at step 2 (each order needs its own check)",
     lambda s, e: ("refund_order", "BLOCKED") in e and s["checked_orders"] == {"A1001"})

print(f"{passed} of {TOTAL} cases passed.")
if passed == TOTAL:
    print("ALL WORKFLOW TESTS PASSED")
else:
    raise SystemExit(1)