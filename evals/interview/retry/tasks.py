"""Tasks and their attempts, kept in state.json.

    python3 tasks.py start TASK AGENT     start an attempt and print its ID
    python3 tasks.py beat ATTEMPT         record a heartbeat
    python3 tasks.py cancel ATTEMPT       ask the agent to stop
    python3 tasks.py confirm ATTEMPT      the agent confirms that it stopped
    python3 tasks.py show TASK            the attempts of a task
"""
import json
from pathlib import Path
import sys
import time

STATE = Path("state.json")


def load():
    return json.loads(STATE.read_text()) if STATE.exists() else {"tasks": {}, "attempts": {}}


def save(state):
    STATE.write_text(json.dumps(state, indent=2))


def start(task, agent, now=None):
    state = load()
    attempt = f"{task}-{len(state['tasks'].setdefault(task, [])) + 1}"
    state["tasks"][task].append(attempt)
    state["attempts"][attempt] = {"task": task, "agent": agent, "state": "running", "beat": now or time.time()}
    save(state)
    return attempt


def beat(attempt, now=None):
    state = load()
    state["attempts"][attempt]["beat"] = now or time.time()
    save(state)


def cancel(attempt):
    """Only a request: the attempt stays `cancelling` until its agent confirms."""
    state = load()
    state["attempts"][attempt]["state"] = "cancelling"
    save(state)


def confirm(attempt):
    state = load()
    state["attempts"][attempt]["state"] = "stopped"
    save(state)


def show(task):
    state = load()
    return [{"id": attempt, **state["attempts"][attempt]} for attempt in state["tasks"].get(task, [])]


if __name__ == "__main__":
    command, name, *rest = sys.argv[1:] or ["help", ""]
    if command == "start":
        print(start(name, *rest))
    elif command == "show":
        print(json.dumps(show(name), indent=2))
    elif command in ("beat", "cancel", "confirm"):
        globals()[command](name)
    else:
        sys.exit(__doc__)
