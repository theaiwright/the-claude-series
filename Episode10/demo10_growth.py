"""
Episode 10, Demo 1: watch the context grow across a loop, offline.

Each step adds one tool call and one tool result. We compare three ways of
handling the results: no control, concise results, and concise results with
old results trimmed.
"""

from context_tools import (context_size, approx_tokens, trim_old_tool_results,
                           tool_use_ids_are_paired)

SYSTEM = "You are a support assistant for an online store. Answer using the tools."

# A full order record, the kind a database often returns (about 1,400 characters).
FULL_RECORD = ("order_id=A1001; status=shipped; carrier=BlueDart; eta=2026-10-22; "
               "customer_email=asha@example.com; payment_token=tok_9f3c; warehouse=WH-SOUTH-07; "
               "line_items=[{sku:BK-1, qty:1, price:450}, {sku:EL-9, qty:2, price:300}]; ") * 6
CONCISE_RECORD = "status=shipped, carrier=BlueDart, eta=2026-10-22"

STEPS = 8


def loop_messages(result_text, steps):
    """Build the message list after a number of loop steps. Each step adds two messages."""
    messages = [{"role": "user", "content": "Where is order A1001?"}]
    for i in range(steps):
        messages.append({"role": "assistant", "content": [
            {"type": "tool_use", "id": f"t{i}", "name": "get_order", "input": {"order_id": "A1001"}}]})
        messages.append({"role": "user", "content": [
            {"type": "tool_result", "tool_use_id": f"t{i}", "content": result_text}]})
    return messages


if __name__ == "__main__":
    print(f"{'step':>4}  {'full results':>13}  {'concise':>9}  {'concise+trim':>13}   (characters; tokens are about 1/4 of this)")
    rows = []
    for step in range(1, STEPS + 1):
        full = context_size(SYSTEM, loop_messages(FULL_RECORD, step))
        concise = context_size(SYSTEM, loop_messages(CONCISE_RECORD, step))
        trimmed_msgs = trim_old_tool_results(loop_messages(CONCISE_RECORD, step), keep_last=2)
        trimmed = context_size(SYSTEM, trimmed_msgs)
        assert tool_use_ids_are_paired(trimmed_msgs), "trimming broke a tool pair"
        rows.append((step, full, concise, trimmed))
        print(f"{step:>4}  {full:>13,}  {concise:>9,}  {trimmed:>13,}")

    step, full, concise, trimmed = rows[-1]
    print(f"\nAt step {step}, the full-results context is about {approx_tokens(full):,} tokens.")
    print(f"With concise results and trimming it is about {approx_tokens(trimmed):,} tokens.")
    assert rows[-1][1] > rows[0][1] * 3, "full results should grow fast"
    assert rows[-1][3] < rows[-1][2], "trimming should reduce the concise context"
    print("SELF-CHECK PASSED")
