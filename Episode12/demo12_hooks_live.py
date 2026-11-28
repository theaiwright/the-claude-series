"""Live demo: the real model calls the tools, and the hooks decide what runs.
Needs ANTHROPIC_API_KEY. Run:  python3 demo12_hooks_live.py
"""
import anthropic
import hooks
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
client = anthropic.Anthropic()

print("CASE 1: read an order (private fields must not reach the model)")
answer = hooks.run_case(client, "What is the status of order A1001?")
print("ANSWER:", answer)
print()

print("CASE 2: a large refund (the hook must block it)")
answer = hooks.run_case(client, "Please refund order A1002 in full, 900 rupees.")
print("ANSWER:", answer)
print()

print("AUDIT LOG")
for entry in hooks.AUDIT_LOG:
    status = "allowed" if entry["allowed"] else "BLOCKED"
    print(f"  {entry['time']}  {entry['tool']:<14} {entry['input']}  {status}  ({entry['note']})")
