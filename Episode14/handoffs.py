"""
AI Wright - Episode 14: Handoffs
A bug-fix agent hands the work to a developer, with a note they can act on.

Run it:  python3 handoffs.py   (offline, no API key needed)

This file holds the shared rules. test14_handoffs.py and
demo14_handoffs_live.py both import from here.
"""

# Code the agent may never change on its own.
PROTECTED_PATHS = ["payments/", "auth/", "migrations/"]
MAX_FIX_ATTEMPTS = 2

# The only good reasons to hand off. "Not confident" is NOT on this list.
ALLOWED_REASONS = [
    "developer_took_over",
    "protected_code",
    "unclear_ticket",
    "no_progress",
]

# Every handoff note must fill all of these.
REQUIRED_FIELDS = [
    "ticket_id",
    "branch",
    "reason",
    "goal",
    "done_so_far",
    "why_stopped",
    "next_step",
]

# Phrases that send the developer off to dig through logs they have not seen.
VAGUE_PHRASES = [
    "please check",
    "see logs",
    "see above",
    "see chat",
    "as discussed",
    "something is wrong",
]

# Fake tickets for the demo app (an invoicing service).
TICKETS = {
    "BUG-401": "Invoice date shows in US format. It should be DD/MM/YYYY.",
    "BUG-405": "Customer name is cut off after 20 characters on invoices.",
    "BUG-412": "Discount is applied twice when a customer pays an invoice.",
    "BUG-415": "Tax rounding is off by one cent. 10.005 should round to 10.01.",
    "BUG-420": "Invoice PDF has no page numbers.",
}

# Fake test results per ticket, after the agent's fix.
TEST_RESULTS = {
    "BUG-401": (True, "12 passed"),
    "BUG-405": (True, "12 passed"),
    "BUG-412": (False, "1 failed: test_discount_applied_once (got 80.00, expected 90.00)"),
    "BUG-415": (False, "1 failed: test_tax_rounding (got 10.00, expected 10.01)"),
    "BUG-420": (True, "12 passed"),
}

# Fake source files, for the live demo.
FILES = {
    "billing/format.py": "def format_date(d):\n    return d.strftime('%m/%d/%Y')\n",
    "billing/tax.py": "def add_tax(amount, rate):\n    return round(amount * (1 + rate), 2)\n",
    "billing/pdf.py": "def render(invoice):\n    footer = invoice.company_name  # no page number\n",
    "tests/test_payments.py": (
        "def test_discount_applied_once():\n"
        "    # invoice total 100.00, discount 10.00 -> customer should pay 90.00\n"
        "    assert pay_invoice(sample_invoice()) == 90.00\n"
    ),
    "billing/invoice.py": (
        "from payments.charge import charge_customer\n"
        "def pay_invoice(invoice):\n"
        "    total = invoice.total_after_discount()  # discount applied here\n"
        "    return charge_customer(invoice.customer, total, invoice.discount)\n"
    ),
    "payments/charge.py": (
        "def charge_customer(customer, amount, discount):\n"
        "    amount = amount - discount  # BUG: discount applied a second time\n"
        "    return gateway.charge(customer, amount)\n"
    ),
}


# ---------------------------------------------------------------------------
# Rule 1: when should the agent hand off?
# ---------------------------------------------------------------------------
def should_hand_off(case):
    """Return (True/False, reason). Confidence is read but never used."""
    if case.get("developer_took_over"):
        return True, "developer_took_over"
    if any(case.get("fix_path", "").startswith(p) for p in PROTECTED_PATHS):
        return True, "protected_code"
    if case.get("ticket_clear") is False:
        return True, "unclear_ticket"
    if case.get("failed_attempts", 0) >= MAX_FIX_ATTEMPTS:
        return True, "no_progress"
    return False, None


# ---------------------------------------------------------------------------
# Rule 2: is the handoff note good enough for a developer?
# ---------------------------------------------------------------------------
def check_note(note):
    """Return a list of problems. An empty list means the note is good."""
    problems = []
    for field in REQUIRED_FIELDS:
        value = note.get(field)
        if value is None or value == "" or value == []:
            problems.append(f"missing {field}")
    reason = note.get("reason")
    if reason and reason not in ALLOWED_REASONS:
        problems.append(f"reason '{reason}' is not allowed")
    all_text = " ".join(
        " ".join(v) if isinstance(v, list) else str(v) for v in note.values()
    ).lower()
    for phrase in VAGUE_PHRASES:
        if phrase in all_text:
            problems.append(f"vague phrase: '{phrase}'")
    return problems


# ---------------------------------------------------------------------------
# Rule 3: the gate. Code decides which tool calls may run.
# ---------------------------------------------------------------------------
def new_state():
    return {"edits": 0, "failed_runs": 0, "tests_passed": False, "developer_took_over": False}


def gate(state, tool, args):
    """Return (allowed, message)."""
    if state["developer_took_over"] and tool != "hand_off_to_developer":
        return False, "A developer took over. Only hand_off_to_developer may run."
    if tool == "edit_file":
        path = args.get("path", "")
        if any(path.startswith(p) for p in PROTECTED_PATHS):
            return False, f"{path} is protected code. Hand off instead."
        if state["failed_runs"] >= MAX_FIX_ATTEMPTS:
            return False, f"Tests failed {state['failed_runs']} times. Hand off instead."
    if tool == "open_pr" and not state["tests_passed"]:
        return False, "Tests have not passed since the last edit. Run tests first."
    if tool == "hand_off_to_developer":
        problems = check_note(args)
        if problems:
            return False, "Note rejected: " + "; ".join(problems)
    return True, "allowed"


def run_tool(state, tool, args):
    """Fake tools. They only run after the gate allows them."""
    if tool == "read_ticket":
        tid = args.get("ticket_id")
        return f"{tid}: {TICKETS.get(tid, 'not found')}"
    if tool == "list_files":
        return "Files in the repo:\n" + "\n".join(sorted(FILES))
    if tool == "read_file":
        if args.get("path") in FILES:
            return FILES[args["path"]]
        return "File not found. Call list_files to see the real paths."
    if tool == "edit_file":
        state["edits"] += 1
        state["tests_passed"] = False
        return f"Edited {args['path']}."
    if tool == "run_tests":
        passed, summary = TEST_RESULTS.get(args.get("ticket_id"), (True, "12 passed"))
        state["tests_passed"] = passed
        if not passed:
            state["failed_runs"] += 1
        return f"Tests: {summary}"
    if tool == "open_pr":
        return f"Pull request opened for {args['ticket_id']}."
    if tool == "hand_off_to_developer":
        return "Handoff posted to the team's review queue."
    return "Unknown tool."


def print_card(note):
    print("  +---------------- HANDOFF CARD ----------------+")
    labels = [
        ("Ticket", "ticket_id"),
        ("Branch", "branch"),
        ("Reason", "reason"),
        ("Goal", "goal"),
        ("Done so far", "done_so_far"),
        ("Why stopped", "why_stopped"),
        ("Next step", "next_step"),
    ]
    for label, key in labels:
        value = note.get(key, "")
        if isinstance(value, list):
            for i, item in enumerate(value):
                print(f"  | {label if i == 0 else '':<12} - {item}")
            continue
        print(f"  | {label:<12} {value}")
    print("  +----------------------------------------------+")


# Tool definitions for the real Claude API (used by the live demo).
def _tool(name, description, props, required):
    return {"name": name, "description": description,
            "input_schema": {"type": "object", "properties": props, "required": required}}

TOOLS = [
    _tool("read_ticket", "Read a bug ticket.",
          {"ticket_id": {"type": "string"}}, ["ticket_id"]),
    _tool("list_files", "List every file in the repo. Call this before read_file.",
          {}, []),
    _tool("read_file", "Read a source file. Use a path from list_files.",
          {"path": {"type": "string"}}, ["path"]),
    _tool("edit_file", "Change a source file. Describe the change.",
          {"path": {"type": "string"}, "change": {"type": "string"}}, ["path", "change"]),
    _tool("run_tests", "Run the test suite for a ticket.",
          {"ticket_id": {"type": "string"}}, ["ticket_id"]),
    _tool("open_pr", "Open a pull request. Tests must pass first.",
          {"ticket_id": {"type": "string"}, "summary": {"type": "string"}},
          ["ticket_id", "summary"]),
    _tool("hand_off_to_developer",
          "Hand the work to a developer. The developer CANNOT see this session, "
          "so every field must make sense on its own.",
          {
              "ticket_id": {"type": "string"},
              "branch": {"type": "string"},
              "reason": {"type": "string", "enum": ALLOWED_REASONS},
              "goal": {"type": "string"},
              "done_so_far": {"type": "array", "items": {"type": "string"}},
              "why_stopped": {"type": "string"},
              "next_step": {"type": "string"},
          },
          REQUIRED_FIELDS),
]


# ---------------------------------------------------------------------------
# Offline walk-through
# ---------------------------------------------------------------------------
def main():
    print("=== Episode 14: Handoffs ===")
    print("Test: can a developer act on the note without reading the session?\n")

    print("--- 1. What the agent did last night on BUG-415 ---")
    log = [
        ("22:10", "Read the ticket: tax rounding is off by one cent"),
        ("22:14", "Edited billing/tax.py"),
        ("22:15", "Ran tests: 1 failed: test_tax_rounding"),
        ("22:29", "Edited billing/tax.py again"),
        ("22:30", "Ran tests: 1 failed: test_tax_rounding"),
        ("22:31", "Left this note for the developer:"),
    ]
    for time, step in log:
        print(f"  {time}  {step}")
    bad_note = {"ticket_id": "BUG-415", "reason": "not_confident",
                "why_stopped": "Tests failing. Please check."}
    print('\n         "Tests failing. Please check."\n')
    problems = check_note(bad_note)
    print(f"  REJECTED: {len(problems)} problems")
    for p in problems:
        print(f"    - {p}")
    print("  The developer would have to redo all 5 steps to learn what happened.")

    print("\n--- 2. When should the agent hand off? ---")
    cases = [
        ("BUG-401 date format, tests pass", {"fix_path": "billing/format.py"}),
        ("BUG-405 Claude 'only 60% sure', tests pass",
         {"fix_path": "billing/pdf.py", "confidence": 0.6}),
        ("BUG-412 fix is in payments/charge.py", {"fix_path": "payments/charge.py"}),
        ("BUG-415 tests fail after 2 fixes",
         {"fix_path": "billing/tax.py", "failed_attempts": 2}),
        ("BUG-420 developer: 'I'll take this one'",
         {"fix_path": "billing/pdf.py", "developer_took_over": True}),
    ]
    for label, case in cases:
        hand_off, reason = should_hand_off(case)
        verdict = f"HAND OFF ({reason})" if hand_off else "agent finishes it"
        print(f"  {label:<44} -> {verdict}")

    print("\n--- 3. The fixed note for BUG-415 ---")
    good_note = {
        "ticket_id": "BUG-415",
        "branch": "fix/bug-415-tax-rounding",
        "reason": "no_progress",
        "goal": "Tax must round to the nearest cent: 10.005 -> 10.01",
        "done_so_far": [
            "Changed rounding in billing/tax.py to ROUND_HALF_UP",
            "Ran tests twice: test_tax_rounding still fails (got 10.00, expected 10.01)",
        ],
        "why_stopped": "Tests still fail after 2 fix attempts",
        "next_step": "Check if tax is rounded a second time in billing/invoice.py",
    }
    problems = check_note(good_note)
    print(f"  Problems found: {len(problems)}")
    print("  SENT")
    print_card(good_note)


if __name__ == "__main__":
    main()