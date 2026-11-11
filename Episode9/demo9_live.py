"""
Episode 9, Demo 2: the loop with the real Claude API. You need an API key.

On a Mac, set the key in the terminal first:
  export ANTHROPIC_API_KEY=your_key_here
Do not write the key into this file.
"""
import sys

import anthropic
import agent_loop
import os
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

def ask_person(name, args):
    """A human checkpoint. The refund runs only if you type y."""
    answer = input(f"Claude wants to run {name} with {args}. Approve? (y/n): ")
    return answer.strip().lower() == "y"


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY first. See the note at the top of this file.")
        sys.exit(1)

    client = anthropic.Anthropic()
    questions = [
        "Where is order A1001, and how much did it cost?",
        "The customer for A1002 wants their money back. Start the refund.",
    ]
    for question in questions:
        print(f"QUESTION: {question}")
        answer = agent_loop.run_loop(client, question, approve=ask_person)
        print(f"ANSWER: {answer}\n")
