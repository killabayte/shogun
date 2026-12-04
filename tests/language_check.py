#!/usr/bin/env python3
"""Report Cyrillic text in what Shogun writes to a run. Exit 1 when any is found.

    python3 -I tests/language_check.py RUN

Checks the Markdown files at the run's top level and the string values of settings.json,
state.json and history/*.json. It never reads sources/, which holds the user's own evidence.
"""
import json
from pathlib import Path
import sys
import unicodedata


def cyrillic(text):
    return any(unicodedata.name(char, "").startswith("CYRILLIC") for char in text)


def strings(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for item in value.values():
            yield from strings(item)
    elif isinstance(value, list):
        for item in value:
            yield from strings(item)


def main():
    run = Path(sys.argv[1])
    found = [path for path in sorted(run.glob("*.md")) if cyrillic(path.read_text(encoding="utf-8"))]
    for path in [run / "settings.json", run / "state.json", *sorted((run / "history").glob("*.json"))]:
        if path.is_file() and any(cyrillic(text) for text in strings(json.loads(path.read_text(encoding="utf-8")))):
            found.append(path)
    for path in found:
        print(path)
    sys.exit(1 if found else 0)


if __name__ == "__main__":
    main()
