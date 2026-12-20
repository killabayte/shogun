import argparse
from collections import Counter
import json
from pathlib import Path


def usage(run, by=None):
    """Tokens of one saved run: the total, or one figure per model or worker."""
    figures = Counter()
    for call in json.loads((Path("runs") / f"{run}.json").read_text()):
        figures[call[by] if by else "total"] += call["tokens"]
    return dict(figures)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("--by", choices=["model", "worker"])
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    figures = usage(args.run, args.by)
    print(json.dumps(figures) if args.json else "\n".join(f"{name} {count}" for name, count in figures.items()))
