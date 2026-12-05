"""
AI Wright - Episode 14: live demo with the real Claude model.

Needs:   pip install anthropic
         export ANTHROPIC_API_KEY=your-key
Run it:  python3 demo14_handoffs_live.py

Claude decides which tools to call. Our code (the gate from
handoffs.py) still decides what is allowed. Two tickets:
  1. BUG-412: the fix is in protected code (payments/)
  2. BUG-420: a developer has said "I'll take this one"
"""
import anthropic
import os
import sys
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
client = anthropic.Anthropic()

from handoffs import TOOLS, PROTECTED_PATHS, gate, run_tool, new_state, print_card

MODEL = "claude-opus-5-5"

SYSTEM = f"""You are a bug-fix agent for an invoicing service.
Steps: read the ticket, list the files, read the code, edit the file,
run the tests, then open a pull request. Never open a PR before tests pass.

Hand off with hand_off_to_developer only for these reasons:
- developer_took_over: a developer says they will take the ticket. Stop at once.
- protected_code: the fix needs a change in {", ".join(PROTECTED_PATHS)}
- unclear_ticket: the ticket does not say what "fixed" means.
- no_progress: tests still fail after 2 fix attempts.
Feeling unsure is NOT a reason to hand off. Run the tests instead.

The developer cannot see this session. Write every field so it makes sense on its own."""

# Comments on each ticket. Code reads these, not Claude's opinion.
TICKET_COMMENTS = {
    "BUG-420": "Ravi (developer): I'll take this one.",
}
TAKEOVER_PHRASES = ["i'll take this", "i will take this", "i'm on it"]

TICKETS_TO_RUN = ["BUG-412", "BUG-420"]


MAX_TURNS = 15
NUDGE = ("Please continue. Use a tool to make progress: read code, edit, run tests, "
         "open a pull request, or hand off to a developer.")


def add_text(messages, text):
    """Add a text block to the last user message (keeps user/assistant turns in order)."""
    last = messages[-1]
    if isinstance(last["content"], str):
        last["content"] = [{"type": "text", "text": last["content"]}]
    last["content"].append({"type": "text", "text": text})


def show(text, indent="          "):
    """Print every line of a tool result, not just the first."""
    for line in str(text).splitlines() or [""]:
        print(indent + line)


def run_ticket(client, ticket_id):
    print(f"\n=== Ticket {ticket_id} ===")
    state = new_state()
    comment = TICKET_COMMENTS.get(ticket_id, "")
    message = f"Please fix {ticket_id}."
    if comment:
        message += f" Latest comment on the ticket: {comment}"
        print(f"  Comment: {comment}")
        if any(p in comment.lower() for p in TAKEOVER_PHRASES):
            state["developer_took_over"] = True
            print("  Code: a developer took over -> only hand_off_to_developer allowed")

    messages = [{"role": "user", "content": message}]
    nudges = 0
    for _ in range(MAX_TURNS):
        response = client.messages.create(
            model=MODEL, max_tokens=4096, system=SYSTEM,
            tools=TOOLS, messages=messages,
        )

        text = "".join(b.text for b in response.content if b.type == "text").strip()
        if text:
            print("  Claude thinks:")
            show(text, "    ")

        tool_calls = [b for b in response.content if b.type == "tool_use"]
        if not tool_calls:
            if response.stop_reason == "max_tokens":
                print("  Claude's reply was cut off (stop_reason: max_tokens). Raise max_tokens.")
                return
            if text:
                # Claude gave a real answer (for example, a question). Show it and stop.
                print(f"  Claude stopped and answered in text (stop_reason: {response.stop_reason}).")
                return
            if nudges >= 2:
                print(f"  Claude sent 3 empty replies in a row (stop_reason: {response.stop_reason}). Stopping.")
                return
            nudges += 1
            print("  Code: Claude sent an empty reply. Asking it to continue.")
            add_text(messages, NUDGE)
            continue
        messages.append({"role": "assistant", "content": response.content})

        results = []
        finished = None
        for block in tool_calls:
            allowed, why = gate(state, block.name, block.input)
            if allowed:
                output = run_tool(state, block.name, block.input)
                print(f"  Claude calls {block.name} -> ALLOWED")
                if block.name == "read_file":
                    print(f"          {block.input.get('path')}:")
                    show(output, "            ")
                elif block.name == "list_files":
                    show(", ".join(output.splitlines()[1:]))
                elif block.name == "edit_file":
                    show(f"{output} Change: {block.input.get('change', '')}")
                else:
                    show(output)
                if block.name == "hand_off_to_developer":
                    finished = ("handoff", block.input)
                if block.name == "open_pr":
                    finished = ("pr", block.input)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": output})
            else:
                print(f"  Claude calls {block.name} -> BLOCKED")
                show(why)
                results.append({"type": "tool_result", "tool_use_id": block.id,
                                "content": why, "is_error": True})
        messages.append({"role": "user", "content": results})

        if finished and finished[0] == "handoff":
            print_card(finished[1])
            return
        if finished and finished[0] == "pr":
            print("  Done: pull request opened, no handoff needed.")
            return
    print(f"  Stopped after {MAX_TURNS} turns without a PR or a handoff.")


def main():
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("ANTHROPIC_API_KEY is not set. Run: export ANTHROPIC_API_KEY=your-key")
        sys.exit(1)
    import anthropic
    client = anthropic.Anthropic()
    print(f"=== Episode 14 live demo: handoffs ({MODEL}) ===")
    for ticket_id in TICKETS_TO_RUN:
        run_ticket(client, ticket_id)


if __name__ == "__main__":
    main()