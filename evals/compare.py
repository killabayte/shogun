#!/usr/bin/env python3
"""A blind side-by-side sheet of two eval runs, and the result once the user has judged it.

    python3 evals/compare.py BASELINE CANDIDATE           # write the sheet
    python3 evals/compare.py BASELINE CANDIDATE --reveal  # read the verdicts, show the result

For each task the sheet shows the two plans as X and Y, assigned at random, each with the
number of questions a fresh reader asked. Which run is X stays in a separate mapping file.
The user completes each task's verdict line with "X better", "Y better" or "same", followed by
one sentence. The result is:

    pass           the candidate is better on at least one task and no worse on the other
    user decision  both tasks are "same"; the user decides (question counts are information only)
    fail           the baseline is better on either task
"""
import argparse
import json
from pathlib import Path
import random
import re
import sys

HERE = Path(__file__).resolve().parent
CHOICES = ("X better", "Y better", "same")


def load(results, label):
    folder = results / label
    if not folder.is_dir():
        sys.exit(f"compare.py: no results for '{label}' in {results}")
    runs = {}
    for record_file in sorted(folder.glob("*/record.json")):
        record = json.loads(record_file.read_text(encoding="utf-8"))
        if not record.get("valid"):
            sys.exit(f"compare.py: {label}/{record_file.parent.name} is invalid "
                     f"({record.get('reason', 'no reason recorded')}); rerun it before comparing")
        runs[record_file.parent.name] = (record, (record_file.parent / "plan.md").read_text(encoding="utf-8"))
    return runs


def classify(outcomes):
    """Outcomes per task are 'candidate', 'baseline' or 'same'."""
    if "baseline" in outcomes:
        return "fail"
    if "candidate" in outcomes:
        return "pass"
    return "user decision"


def write_sheet(baseline, candidate, tasks, sheet, mapping_file):
    mapping, parts = {}, ["# Blind comparison\n",
                          "For each task, read the task and both plans. Then complete the task's verdict line "
                          "with `X better`, `Y better` or `same`, followed by one sentence. Which run wrote "
                          "which plan is hidden. The fresh reader's question count is information only.\n"]
    for task in tasks:
        labels = [baseline, candidate]
        random.SystemRandom().shuffle(labels)
        mapping[task] = {"X": labels[0], "Y": labels[1]}
        runs = {baseline: tasks[task][0], candidate: tasks[task][1]}
        parts.append(f"\n---\n\n## Task {task}\n\n{runs[baseline][0].get('task_text', '')}")
        for letter, label in zip("XY", labels):
            record, plan = runs[label]
            parts.append(f"\n---\n\n### Plan {letter} (the fresh reader asked {len(record['questions'])} "
                         f"questions)\n\n{plan.strip()}\n")
        parts.append(f"\n---\n\nVerdict for {task}: \n")
    sheet.write_text("".join(parts), encoding="utf-8")
    mapping_file.write_text(json.dumps({"baseline": baseline, "candidate": candidate, "tasks": mapping},
                                       indent=2) + "\n", encoding="utf-8")


def reveal(sheet, mapping_file, tasks):
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    text = sheet.read_text(encoding="utf-8")
    lines, outcomes = [], []
    for task in mapping["tasks"]:
        found = re.findall(rf"^Verdict for {re.escape(task)}:[ \t]*(X better|Y better|same)\b(.*)$",
                           text, flags=re.MULTILINE | re.IGNORECASE)
        if not found:
            sys.exit(f"compare.py: complete the verdict line for {task} with X better, Y better or same")
        choice, sentence = found[-1][0].lower(), found[-1][1].strip(" -—:")
        letters = mapping["tasks"][task]
        winner = letters["X"] if choice == "x better" else letters["Y"] if choice == "y better" else None
        outcome = ("same" if winner is None else
                   "candidate" if winner == mapping["candidate"] else "baseline")
        outcomes.append(outcome)
        counts = {label: len(tasks[task][index][0]["questions"])
                  for index, label in enumerate((mapping["baseline"], mapping["candidate"]))}
        lines.append(f"{task}: X = {letters['X']}, Y = {letters['Y']}; verdict {choice} -> {outcome}"
                     f"{' (' + sentence + ')' if sentence else ''}; fresh-reader questions "
                     + ", ".join(f"{label} {count}" for label, count in counts.items()))
    return lines, classify(outcomes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--reveal", action="store_true", help="read the verdicts and print the result")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()
    base, cand = load(args.results, args.baseline), load(args.results, args.candidate)
    if set(base) != set(cand) or not base:
        sys.exit(f"compare.py: the runs cover different tasks: {sorted(base)} and {sorted(cand)}")
    tasks = {name: (base[name], cand[name]) for name in sorted(base)}
    stem = args.results / f"compare-{args.baseline}-{args.candidate}"
    sheet, mapping_file = stem.with_suffix(".md"), stem.with_suffix(".mapping.json")
    if args.reveal:
        if not (sheet.is_file() and mapping_file.is_file()):
            sys.exit(f"compare.py: write the sheet first: python3 evals/compare.py {args.baseline} {args.candidate}")
        lines, result = reveal(sheet, mapping_file, tasks)
        print("\n".join(lines + [f"Result: {result}"]))
        return
    if sheet.exists():
        sys.exit(f"compare.py: {sheet} already exists; judge it, or remove it and its mapping to start over")
    write_sheet(args.baseline, args.candidate, tasks, sheet, mapping_file)
    print(f"Sheet: {sheet}\nMapping (do not open before judging): {mapping_file}")


if __name__ == "__main__":
    main()
