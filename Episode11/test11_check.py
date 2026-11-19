"""Test harness for sessions.py with a fake client. Run it before recording."""

import os
import tempfile
from types import SimpleNamespace as Obj

import sessions


class FakeMessages:
    def __init__(self, replies):
        self.replies = list(replies)

    def create(self, **kwargs):
        return self.replies.pop(0)


class FakeClient:
    def __init__(self, replies):
        self.messages = FakeMessages(replies)


def reply(stop, *blocks):
    return Obj(stop_reason=stop, content=list(blocks))


def text(t):
    return Obj(type="text", text=t)


def use(i, name, inp):
    return Obj(type="tool_use", id=i, name=name, input=inp)


quiet = lambda *a, **k: None
folder = tempfile.mkdtemp()

# Turn 1 uses a tool. Turn 2 answers from history. The fork gets its own turn.
client = FakeClient([
    reply("tool_use", use("t1", "get_order", {"order_id": "A1001"})),
    reply("end_turn", text("Order A1001 has shipped.")),
    reply("end_turn", text("The amount of A1001 is 1200.")),
    reply("end_turn", text("Order A1002 was delivered.")),
])

s = sessions.new_session("orders")
assert sessions.run_turn(client, s, "Where is A1001?", quiet) == "Order A1001 has shipped."
path = sessions.save_session(s, folder)

# Round trip: what is saved is what is loaded.
loaded = sessions.load_session(path)
assert loaded == sessions.to_plain(s) or loaded["messages"] == s["messages"], "round trip changed the session"
assert sessions.check_session(loaded) == [], sessions.check_session(loaded)

# Resume, then ask a follow-up that needs the history.
assert sessions.run_turn(client, loaded, "What is the amount?", quiet) == "The amount of A1001 is 1200."
sessions.save_session(loaded, folder)

# Fork: the copy has the history, and the original file does not change.
before = len(sessions.load_session(path)["messages"])
fork = sessions.fork_session(loaded, "orders-branch")
assert fork["parent"] == loaded["id"] and fork["id"] != loaded["id"]
assert sessions.run_turn(client, fork, "What about A1002?", quiet) == "Order A1002 was delivered."
fork_path = sessions.save_session(fork, folder)
assert len(sessions.load_session(path)["messages"]) == before, "fork changed the original"
assert len(sessions.load_session(fork_path)["messages"]) > before

# Broken session: a tool request with no result must be reported.
broken = sessions.new_session("broken")
broken["messages"] = [
    {"role": "user", "content": "x"},
    {"role": "assistant", "content": [{"type": "tool_use", "id": "z1", "name": "get_order", "input": {}}]},
]
assert sessions.check_session(broken), "broken session should have problems"

print("ALL SESSION TESTS PASSED")
