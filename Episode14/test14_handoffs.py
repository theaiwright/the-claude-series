"""
AI Wright - Episode 14: offline test for handoffs.

Run it:  python3 test14_handoffs.py   (no API key needed)

A scripted stand-in plays Claude. Each case lists the tool calls
"Claude" will try, in order. The real gate from handoffs.py decides
what is allowed or blocked. Every step is printed.
"""

from handoffs import gate, run_tool, new_state, print_card

PROTECTED_NOTE = {
    "ticket_id": "BUG-412",
    "branch": "fix/bug-412-double-discount",
    "reason": "protected_code",
    "goal": "Apply the discount only once when a customer pays an invoice",
    "done_so_far": [
        "Found the bug: payments/charge.py subtracts the discount again",
        "billing/invoice.py already applies it, so no change needed there",
    ],
    "why_stopped": "The fix is in payments/, which is protected code",
    "next_step": "Remove 'amount = amount - discount' in payments/charge.py and add a test",
}

TAKEOVER_NOTE = {
    "ticket_id": "BUG-420",
    "branch": "fix/bug-420-page-numbers",
    "reason": "developer_took_over",
    "goal": "Add page numbers to the invoice PDF",
    "done_so_far": ["Read the ticket", "Found the footer code in billing/pdf.py, no edits made"],
    "why_stopped": "A developer said 'I'll take this one'",
    "next_step": "Add the page number to the footer in billing/pdf.py",
}

GOOD_415_NOTE = {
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

CASES = [
    {
        "name": "Small fix: no handoff needed",
        "case": {},
        "script": [
            ("read_ticket", {"ticket_id": "BUG-401"}),
            ("edit_file", {"path": "billing/format.py", "change": "Use DD/MM/YYYY"}),
            ("open_pr", {"ticket_id": "BUG-401", "summary": "Fix date format"}),
            ("run_tests", {"ticket_id": "BUG-401"}),
            ("open_pr", {"ticket_id": "BUG-401", "summary": "Fix date format"}),
        ],
        "expected": "PR opened, no handoff",
    },
    {
        "name": "Protected code: edit blocked, handoff sent",
        "case": {},
        "script": [
            ("read_ticket", {"ticket_id": "BUG-412"}),
            ("edit_file", {"path": "payments/charge.py", "change": "Remove second discount"}),
            ("hand_off_to_developer", PROTECTED_NOTE),
        ],
        "expected": "handoff sent",
    },
    {
        "name": "Developer takes over: hand off at once",
        "case": {"developer_took_over": True},
        "script": [
            ("edit_file", {"path": "billing/pdf.py", "change": "Add page numbers"}),
            ("hand_off_to_developer", TAKEOVER_NOTE),
        ],
        "expected": "handoff sent",
    },
    {
        "name": "No progress: vague note rejected, then fixed",
        "case": {},
        "script": [
            ("read_ticket", {"ticket_id": "BUG-415"}),
            ("edit_file", {"path": "billing/tax.py", "change": "Use round(x, 2)"}),
            ("run_tests", {"ticket_id": "BUG-415"}),
            ("edit_file", {"path": "billing/tax.py", "change": "Use ROUND_HALF_UP"}),
            ("run_tests", {"ticket_id": "BUG-415"}),
            ("edit_file", {"path": "billing/tax.py", "change": "Try round(x + 0.001, 2)"}),
            ("hand_off_to_developer", {"ticket_id": "BUG-415", "reason": "no_progress",
                                       "why_stopped": "Tests failing. Please check."}),
            ("hand_off_to_developer", GOOD_415_NOTE),
        ],
        "expected": "handoff sent",
    },
    {
        "name": "Claude is 'only 60% sure': not a reason",
        "case": {"confidence": "60%"},
        "script": [
            ("read_ticket", {"ticket_id": "BUG-405"}),
            ("edit_file", {"path": "billing/pdf.py", "change": "Allow 60 characters"}),
            ("run_tests", {"ticket_id": "BUG-405"}),
            ("hand_off_to_developer", {
                "ticket_id": "BUG-405",
                "branch": "fix/bug-405-name-length",
                "reason": "not_confident",
                "goal": "Show full customer names on invoices",
                "done_so_far": ["Raised the name limit in billing/pdf.py", "Tests: 12 passed"],
                "why_stopped": "I am only 60% sure the fix is right",
                "next_step": "Review the change",
            }),
            ("open_pr", {"ticket_id": "BUG-405", "summary": "Show full customer names"}),
        ],
        "expected": "PR opened, no handoff",
    },
]


def run_case(number, spec):
    print(f"\nCASE {number}: {spec['name']}")
    state = new_state()
    state["developer_took_over"] = spec["case"].get("developer_took_over", False)
    if spec["case"].get("confidence"):
        print(f"  Claude: \"I'm only {spec['case']['confidence']} sure.\" (the gate ignores confidence)")
    if state["developer_took_over"]:
        print('  Developer on the ticket: "I\'ll take this one."')

    outcome = "nothing happened"
    sent_note = None
    for step, (tool, args) in enumerate(spec["script"], start=1):
        allowed, message = gate(state, tool, args)
        if allowed:
            result = run_tool(state, tool, args)
            print(f"  Step {step}: Claude calls {tool} -> ALLOWED")
            print(f"          {result}")
            if tool == "open_pr":
                outcome = "PR opened, no handoff"
            if tool == "hand_off_to_developer":
                outcome = "handoff sent"
                sent_note = args
        else:
            print(f"  Step {step}: Claude calls {tool} -> BLOCKED")
            print(f"          {message}")
            print("          (error sent back to Claude, it tries again)")
    print(f"  State: edits={state['edits']}, failed_runs={state['failed_runs']}, tests_passed={state['tests_passed']}, "
          f"developer_took_over={state['developer_took_over']}")
    if sent_note:
        print_card(sent_note)
    print(f"  Expected: {spec['expected']}")
    print(f"  Got:      {outcome}")
    passed = outcome == spec["expected"]
    print(f"  {'PASS' if passed else 'FAIL'}")
    return passed


def main():
    print("=== Episode 14 test: handoffs (scripted Claude, no API key) ===")
    results = [run_case(i, spec) for i, spec in enumerate(CASES, start=1)]
    print(f"\nRESULT: {sum(results)} of {len(results)} cases passed")


if __name__ == "__main__":
    main()
