"""
Episode 9, Demo 1: the loop with a scripted model. No API key needed.

A scripted client plays the part of Claude. It returns the same kinds of
responses that the real API returns, so you can watch the loop work.
"""

from types import SimpleNamespace as Obj
import agent_loop


class ScriptedMessages:
    """Returns responses from a fixed list, one per call."""

    def __init__(self, responses):
        self.responses = list(responses)

    def create(self, **kwargs):
        return self.responses.pop(0)


class ScriptedClient:
    def __init__(self, responses):
        self.messages = ScriptedMessages(responses)


def use(id, name, input):
    return Obj(type="tool_use", id=id, name=name, input=input)


def text(value):
    return Obj(type="text", text=value)


def reply(stop_reason, *blocks):
    return Obj(stop_reason=stop_reason, content=list(blocks))


def run_case(title, responses, approve=lambda name, args: False, max_steps=agent_loop.MAX_STEPS):
    print(f"=== {title} ===")
    answer = agent_loop.run_loop(ScriptedClient(responses), "Check A1001 and A1002, and refund A1002.",
                                 approve=approve, max_steps=max_steps)
    print(f"ANSWER: {answer}\n")
    return answer


if __name__ == "__main__":
    # Case 1: two read-only tools in one response, then a refund that is not approved.
    answer1 = run_case("Case 1: parallel tools, then a refund that is not approved", [
        reply("tool_use", text("Checking both orders."),
              use("t1", "get_order", {"order_id": "A1001"}),
              use("t2", "get_order", {"order_id": "A1002"})),
        reply("tool_use", use("t3", "refund_order", {"order_id": "A1002"})),
        reply("end_turn", text("Order A1001 has shipped. The refund for A1002 is pending approval.")),
    ])

    # Case 2: the model asks for a tool that does not exist, and a bad order id.
    run_case("Case 2: unknown tool and a bad order id, then recovery", [
        reply("tool_use", use("t4", "cancel_order", {"order_id": "A1001"}),
              use("t5", "get_order", {"order_id": "Z9"})),
        reply("end_turn", text("I could not find that order. Please check the order id.")),
    ])

    # Case 3: a model that never stops asking for tools. The step limit stops it.
    run_case("Case 3: the model keeps asking, and the step limit stops it", [
        reply("tool_use", use(f"loop{i}", "get_order", {"order_id": "A1001"})) for i in range(10)
    ], max_steps=3)

    # Self-check: these are the results the lesson promises.
    assert answer1.startswith("Order A1001 has shipped"), answer1
    print("SELF-CHECK PASSED")
