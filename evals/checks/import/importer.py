"""Add a stock file to stock.json: python3 importer.py FILE [--skip-invalid]"""
import csv
import json
from pathlib import Path
import sys

STOCK = Path("stock.json")


def load(path, skip_invalid=False):
    """Add each row to stock.json. An invalid quantity stops the import there, or is skipped."""
    with open(path, newline="") as source:
        for row in csv.DictReader(source):
            try:
                quantity = int(row["quantity"])
            except ValueError:
                if skip_invalid:
                    continue
                raise
            stock = json.loads(STOCK.read_text()) if STOCK.exists() else {}
            stock[row["item"]] = stock.get(row["item"], 0) + quantity
            STOCK.write_text(json.dumps(stock))


if __name__ == "__main__":
    load(sys.argv[1], skip_invalid="--skip-invalid" in sys.argv[2:])
