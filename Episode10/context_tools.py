"""
Episode 10: managing context.

Context is everything that is sent to Claude in one request. That includes
the instructions, the tool list, every earlier message, and every tool result.
This file has small helpers that show how context grows and how to control it.
Only the standard library is used, so no install or API key is needed.
"""

REMOVED_NOTE = "[older tool result removed to save space]"


def size_of(content):
    """Count the characters in one message's content (a string or a list of blocks)."""
    if isinstance(content, str):
        return len(content)
    total = 0
    for block in content:
        if isinstance(block, dict):
            total += len(str(block.get("content", "")))
        else:
            total += len(getattr(block, "text", "") or "")
    return total


def context_size(system, messages):
    """Total characters sent in one request: instructions plus every message."""
    return len(system) + sum(size_of(m["content"]) for m in messages)


def approx_tokens(chars):
    """Rough estimate: about 4 characters of English text make 1 token."""
    return chars // 4


def trim_old_tool_results(messages, keep_last=2):
    """Replace the content of older tool results with a short note.

    Each tool_result keeps its tool_use_id and is_error flag, so the
    conversation stays valid. Only the bulky text is removed.
    """
    result_turns = [i for i, m in enumerate(messages)
                    if isinstance(m["content"], list)
                    and any(isinstance(b, dict) and b.get("type") == "tool_result" for b in m["content"])]
    old_turns = set(result_turns[:-keep_last]) if keep_last else set(result_turns)

    trimmed = []
    for i, message in enumerate(messages):
        if i in old_turns:
            blocks = [dict(b, content=REMOVED_NOTE) for b in message["content"]]
            trimmed.append({"role": message["role"], "content": blocks})
        else:
            trimmed.append(message)
    return trimmed


def build_system(instructions, pinned_facts):
    """Put the instructions and the key facts into the system part of each request."""
    lines = [instructions]
    if pinned_facts:
        lines.append("Key facts for this customer (keep these in mind):")
        lines += [f"- {name}: {value}" for name, value in pinned_facts.items()]
    return "\n".join(lines)


def tool_use_ids_are_paired(messages):
    """Check that every tool_use has a matching tool_result in the next message."""
    for i, message in enumerate(messages):
        if isinstance(message["content"], list):
            for block in message["content"]:
                if getattr(block, "type", None) == "tool_use" or (isinstance(block, dict) and block.get("type") == "tool_use"):
                    block_id = block.id if hasattr(block, "id") else block["id"]
                    nxt = messages[i + 1] if i + 1 < len(messages) else None
                    if nxt is None or not any(isinstance(b, dict) and b.get("tool_use_id") == block_id
                                              for b in nxt["content"]):
                        return False
    return True
