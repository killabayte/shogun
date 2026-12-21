"""Credits per task, kept in ledger.json. One budget covers all attempts of a task."""
import json
from pathlib import Path

LEDGER = Path("ledger.json")


class OverBudget(Exception):
    pass


def load():
    return json.loads(LEDGER.read_text()) if LEDGER.exists() else {}


def open_task(task, budget):
    ledger = load()
    ledger[task] = {"budget": budget, "spent": 0}
    LEDGER.write_text(json.dumps(ledger))


def charge(task, credits):
    """Charge any attempt of a task; refuse a charge that would pass the task's budget."""
    ledger = load()
    entry = ledger[task]
    if entry["spent"] + credits > entry["budget"]:
        raise OverBudget(f"{task} has {entry['budget'] - entry['spent']} credits left")
    entry["spent"] += credits
    LEDGER.write_text(json.dumps(ledger))
    return entry["budget"] - entry["spent"]
