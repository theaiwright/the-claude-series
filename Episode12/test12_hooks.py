"""Offline test of the hooks, with a scripted client. Checks the hooks, not the model's words."""
from types import SimpleNamespace as Obj
import hooks as h

quiet = lambda *a, **k: None

class Scripted:
    def __init__(self, replies):
        self.replies = list(replies)
        self.messages = self
        self.seen = []
    def create(self, **kw):
        self.seen.append(kw["messages"])
        return self.replies.pop(0)

def reply(stop, *blocks): return Obj(stop_reason=stop, content=list(blocks))
def use(i, n, inp): return Obj(type="tool_use", id=i, name=n, input=inp)
def text(t): return Obj(type="text", text=t)

# Case 1: the model reads an order. The model must not receive the private fields.
c1 = Scripted([
    reply("tool_use", use("a", "get_order", {"order_id": " a1001 "})),
    reply("end_turn", text("Order A1001 has shipped.")),
])
assert h.run_case(c1, "Status of A1001?", quiet) == "Order A1001 has shipped."
tool_result_sent = c1.seen[1][-1]["content"][0]["content"]
assert "tok_9f3c" not in tool_result_sent and "asha@example.com" not in tool_result_sent, tool_result_sent
assert '"status": "shipped"' in tool_result_sent

# Case 2: a refund above the limit is blocked, and the audit log says so.
c2 = Scripted([
    reply("tool_use", use("b", "refund_order", {"order_id": "A1002", "amount": 900})),
    reply("end_turn", text("This refund needs a person.")),
])
h.run_case(c2, "Refund A1002.", quiet)
blocked_result = c2.seen[1][-1]["content"][0]
assert blocked_result["is_error"] is True and "needs a person" in blocked_result["content"]
assert h.AUDIT_LOG[-1]["allowed"] is False

# Case 3: input is cleaned before the rule runs. "300.0" becomes 300, and the refund is allowed.
c3 = Scripted([
    reply("tool_use", use("c", "refund_order", {"order_id": "a1001", "amount": "300.0"})),
    reply("end_turn", text("Refund started.")),
])
h.run_case(c3, "Refund A1001.", quiet)
assert h.AUDIT_LOG[-1] == {**h.AUDIT_LOG[-1], "allowed": True, "input": {"order_id": "A1001", "amount": 300}}, h.AUDIT_LOG[-1]

print("ALL HOOK TESTS PASSED")
print("audit log entries:", len(h.AUDIT_LOG))
for entry in h.AUDIT_LOG:
    print(" ", entry["tool"], entry["input"], "allowed" if entry["allowed"] else "BLOCKED")
