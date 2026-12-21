"""Passed checks, kept in checks.json. Scope `input` outlives the attempt; scope `agent` does not."""
import json
from pathlib import Path

CHECKS = Path("checks.json")


def load():
    return json.loads(CHECKS.read_text()) if CHECKS.exists() else []


def record(task, attempt, name, scope):
    assert scope in ("input", "agent")
    CHECKS.write_text(json.dumps(load() + [{"task": task, "attempt": attempt, "name": name, "scope": scope}]))


def valid(task, attempt):
    """The checks an attempt may rely on: every `input` check of its task, and its own `agent` checks."""
    return sorted(c["name"] for c in load()
                  if c["task"] == task and (c["scope"] == "input" or c["attempt"] == attempt))
