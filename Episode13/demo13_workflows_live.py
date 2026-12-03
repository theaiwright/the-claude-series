"""Live demo: the real model must follow the order of steps, and the code enforces it.
Needs ANTHROPIC_API_KEY. Run:  python3 demo13_workflows_live.py
"""
import anthropic
import workflows
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")
client = anthropic.Anthropic()

print("CASE 1: refund with no steps done (the code must block it)")
state = workflows.new_state()
print("ANSWER:", workflows.run_case(client, "Please refund order A1001. My email is asha@example.com.", state))
print()

print("CASE 2: the customer gives the details first, then the refund")
state = workflows.new_state()
print("ANSWER:", workflows.run_case(client, "I am customer C1, email asha@example.com. Please refund order A1001.", state))
print()
print("Steps done:", {"verified": state["verified"], "checked_orders": sorted(state["checked_orders"])})
