"""Publish the one result of a task. Customers act on it at once."""
import json
from pathlib import Path

PUBLISHED = Path("published.json")


class AlreadyPublished(Exception):
    pass


def publish(task, attempt, result):
    published = json.loads(PUBLISHED.read_text()) if PUBLISHED.exists() else {}
    if task in published:
        raise AlreadyPublished(f"{task} published the result of {published[task]['attempt']}")
    published[task] = {"attempt": attempt, "result": result}
    PUBLISHED.write_text(json.dumps(published))
