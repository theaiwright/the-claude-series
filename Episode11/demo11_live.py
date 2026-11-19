"""
Episode 11, Demo: sessions with the real Claude API. You need an API key.

On a Mac, set the key in the terminal first:
  export ANTHROPIC_API_KEY=your_key_here
Do not write the key into this file.

The demo has three parts:
  1. Start a session and save it to a file.
  2. Resume it from the file in a new step, and ask a follow-up question.
  3. Fork it into a second path, and ask a different question.
The original file is checked at the end, to show that forking did not change it.
"""

import os
import sys

import anthropic
import sessions
from dotenv import load_dotenv

load_dotenv()

ANTHROPIC_API_KEY = os.getenv("ANTHROPIC_API_KEY", "")

FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "saved_sessions")


def show(title, session):
    print(f"\n[{title}] session {session['id']} ({session['name']}), "
          f"{len(session['messages'])} messages stored")


if __name__ == "__main__":
    if not os.environ.get("ANTHROPIC_API_KEY"):
        print("Set ANTHROPIC_API_KEY first. See the note at the top of this file.")
        sys.exit(1)

    client = anthropic.Anthropic()

    # Part 1: start a session.
    main = sessions.new_session("orders")
    print("PART 1: start")
    answer = sessions.run_turn(client, main, "Where is order A1001? Answer in one sentence.")
    path = sessions.save_session(main, FOLDER)
    print("  answer:", answer)
    print("  saved to:", path)

    # Part 2: resume from the file, as if we came back later.
    resumed = sessions.load_session(path)
    show("RESUME", resumed)
    print("  problems found:", sessions.check_session(resumed) or "none")
    answer = sessions.run_turn(client, resumed, "What is the amount of that order?")
    sessions.save_session(resumed, FOLDER)
    print("  answer:", answer)

    # Part 3: fork the session into a second path.
    fork = sessions.fork_session(resumed, "orders-branch")
    show("FORK", fork)
    answer = sessions.run_turn(client, fork, "Forget that. What about order A1002 instead?")
    fork_path = sessions.save_session(fork, FOLDER)
    print("  answer:", answer)
    print("  saved to:", fork_path)

    # Check: the original file still has its own history after the fork.
    original_now = sessions.load_session(path)
    fork_saved = sessions.load_session(fork_path)
    print(f"\nORIGINAL on disk: {len(original_now['messages'])} messages, unchanged by the fork")
    print(f"FORK on disk: {len(fork_saved['messages'])} messages, parent = {fork_saved['parent']}")
