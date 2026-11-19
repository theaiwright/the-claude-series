"""
Episode 10, Demo 2: a fact that is lost, and a fact that is pinned. Offline.

A scripted client plays the model. It can only use what is in the request
it receives. That is the key idea: if a fact is not in the request, the
model cannot use it.
"""

from context_tools import trim_old_tool_results, build_system

INSTRUCTIONS = "You are a support assistant. Answer using the facts you can see."
FILLER_QUESTIONS = [f"Filler question {i}: how are returns handled?" for i in range(1, 6)]
FINAL_QUESTION = "Which order did we look up first?"


def run_session(use_pins, trim, log=print):
    """Run one conversation. The first step looks up order A1002. The last step asks about it."""
    pinned = {}
    messages = []
    seen_requests = []

    def ask(user_text):
        messages.append({"role": "user", "content": user_text})
        request_messages = trim_old_tool_results(messages, keep_last=1) if trim else list(messages)
        system = build_system(INSTRUCTIONS, pinned if use_pins else {})
        seen_requests.append((system, request_messages))
        return request_messages, system

    # Step 1: a tool call that returns the order id. The result goes into the messages.
    messages.append({"role": "user", "content": "Look up the order for customer Priya."})
    messages.append({"role": "assistant", "content": [
        {"type": "tool_use", "id": "t1", "name": "find_order", "input": {"customer": "Priya"}}]})
    messages.append({"role": "user", "content": [
        {"type": "tool_result", "tool_use_id": "t1", "content": "order_id=A1002; status=shipped"}]})
    messages.append({"role": "assistant", "content": "Priya's order has shipped."})
    if use_pins:
        pinned["Priya's order id"] = "A1002"  # the app saves the key fact, outside the messages

    # Steps 2 to 6: ordinary questions that make the conversation longer.
    for i, question in enumerate(FILLER_QUESTIONS, start=2):
        ask(question)
        # Each filler question also makes a tool call, as a real support session often does.
        messages.append({"role": "assistant", "content": [
            {"type": "tool_use", "id": f"t{i}", "name": "get_policy", "input": {"topic": "returns"}}]})
        messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "content": "policy=returns accepted within 30 days"}]})
        messages.append({"role": "assistant", "content": "Returns are accepted within 30 days."})

    # Step 7: the question that needs the fact from step 1.
    request_messages, system = ask(FINAL_QUESTION)
    visible = "A1002" in system or any("A1002" in str(m["content"]) for m in request_messages)
    log(f"  order id A1002 visible to the model: {'yes' if visible else 'no'}")
    answer = "A1002" if visible else "I do not have that order id. Please look it up again."
    log(f"  answer: {answer}")
    return answer


if __name__ == "__main__":
    print("RUN A: no pinned facts, old tool results trimmed")
    answer_a = run_session(use_pins=False, trim=True)
    print("\nRUN B: key fact pinned in the system part, old tool results trimmed")
    answer_b = run_session(use_pins=True, trim=True)
    print("\nRUN C: no pinned facts, no trimming")
    answer_c = run_session(use_pins=False, trim=False)

    assert answer_a.startswith("I do not have"), answer_a
    assert answer_b == "A1002", answer_b
    assert answer_c == "A1002", answer_c
    print("\nSELF-CHECK PASSED")
