#!/usr/bin/env python3
"""A blind side-by-side sheet of two eval runs, and the result once the user has judged it.

    python3 evals/compare.py BASELINE CANDIDATE           # write the sheet
    python3 evals/compare.py BASELINE CANDIDATE --reveal  # read the verdicts, show the result

Both runs need a valid result for every sample task, drafted from the same task files. For each
task the sheet shows the two plans as X and Y, assigned at random, each with the number of
questions a fresh reader asked. Which run is X stays in a separate mapping file. The user
completes the verdict lines at the end of the sheet: "X better", "Y better" or "same", then one
sentence. Only lines below the sheet's verdict marker count. The result is:

    pass           the candidate is better on at least one task and no worse on the other
    user decision  every task is "same"; the user decides (question counts are information only)
    fail           the baseline is better on any task
"""
import argparse
import json
from pathlib import Path
import random
import re
import secrets
import sys

HERE = Path(__file__).resolve().parent
CHOICE = re.compile(r"(X better|Y better|same)\b[\s\-—:.,;]*(\S.*)", re.IGNORECASE)


def fail(message):
    sys.exit(f"compare.py: {message}")


def load(results, label, tasks):
    runs = {}
    for task in tasks:
        path = results / label / task
        record = json.loads((path / "record.json").read_text(encoding="utf-8")) \
            if (path / "record.json").is_file() else {"reason": "not recorded"}
        if not record.get("valid"):
            fail(f"{label}/{task} is not usable ({record.get('reason', 'invalid')}); rerun it before comparing")
        runs[task] = (record, (path / "plan.md").read_text(encoding="utf-8"))
    return runs


def classify(outcomes):
    """Outcomes per task are 'candidate', 'baseline' or 'same'."""
    if "baseline" in outcomes:
        return "fail"
    if "candidate" in outcomes:
        return "pass"
    return "user decision"


def write_sheet(names, base, cand, sheet, mapping_file):
    nonce = secrets.token_hex(8)
    mapping = {"baseline": names[0], "candidate": names[1], "nonce": nonce, "tasks": {}}
    parts = ["# Blind comparison\n\nRead each task and its two plans. Which run wrote which plan is hidden. "
             "The fresh reader's question count is information only. Record your verdicts at the end.\n"]
    for task in base:
        labels = list(names)
        random.SystemRandom().shuffle(labels)
        mapping["tasks"][task] = {"X": labels[0], "Y": labels[1]}
        runs = {names[0]: base[task], names[1]: cand[task]}
        parts.append(f"\n---\n\n## Task {task}\n\n{base[task][0]['task_text'].strip()}\n")
        for letter, label in zip("XY", labels):
            record, plan = runs[label]
            parts.append(f"\n---\n\n### Plan {letter} for {task} (the fresh reader asked "
                         f"{len(record['questions'])} questions)\n\n{plan.strip()}\n")
    parts.append("\n---\n\n## Your verdicts\n\nComplete each line with `X better`, `Y better` or `same`, "
                 f"then one sentence.\n\n<!-- verdicts {nonce} -->\n")
    parts.extend(f"Verdict for {task}: \n" for task in base)
    mapping_file.write_text(json.dumps(mapping, indent=2) + "\n", encoding="utf-8")
    sheet.write_text("".join(parts), encoding="utf-8")


def reveal(names, base, cand, sheet, mapping_file):
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    marker = f"<!-- verdicts {mapping['nonce']} -->"
    text = sheet.read_text(encoding="utf-8")
    if marker not in text:
        fail("the verdict marker at the end of the sheet is missing; restore it")
    answers = dict(re.findall(r"(?m)^Verdict for ([^:]+):[ \t]*(.*)$", text.split(marker, 1)[1]))
    lines, outcomes = [], []
    for task, letters in mapping["tasks"].items():
        found = CHOICE.fullmatch(answers.get(task, "").strip())
        if not found:
            fail(f"complete the verdict line for {task}: X better, Y better or same, then one sentence")
        choice = found.group(1).lower()
        winner = letters["X"] if choice == "x better" else letters["Y"] if choice == "y better" else None
        outcome = "same" if winner is None else "candidate" if winner == names[1] else "baseline"
        outcomes.append(outcome)
        lines.append(f"{task}: X = {letters['X']}, Y = {letters['Y']}; verdict {choice} -> {outcome} "
                     f"({found.group(2).strip()}); fresh-reader questions {names[0]} "
                     f"{len(base[task][0]['questions'])}, {names[1]} {len(cand[task][0]['questions'])}")
    return lines, classify(outcomes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--reveal", action="store_true", help="read the verdicts and print the result")
    parser.add_argument("--tasks", type=Path, default=HERE / "tasks")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()
    names = (args.baseline, args.candidate)
    if args.baseline == args.candidate:
        fail("compare two different runs")
    tasks = sorted(path.name for path in args.tasks.iterdir() if (path / "task.md").is_file())
    base, cand = load(args.results, args.baseline, tasks), load(args.results, args.candidate, tasks)
    for task in tasks:
        if base[task][0].get("task_files") != cand[task][0].get("task_files"):
            fail(f"the two runs drafted {task} from different task files; rerun one of them")
    name = f"compare-{args.baseline}-{args.candidate}"
    sheet, mapping_file = args.results / f"{name}.md", args.results / f"{name}.mapping.json"
    if args.reveal:
        if not (sheet.is_file() and mapping_file.is_file()):
            fail(f"write the sheet first: python3 evals/compare.py {args.baseline} {args.candidate}")
        lines, result = reveal(names, base, cand, sheet, mapping_file)
        print("\n".join(lines + [f"Result: {result}"]))
        return
    if sheet.exists() or mapping_file.exists():
        fail(f"{sheet.name} already exists; judge it, or remove it and its mapping to start over")
    write_sheet(names, base, cand, sheet, mapping_file)
    print(f"Sheet: {sheet}\nMapping (do not open before judging): {mapping_file}")


if __name__ == "__main__":
    main()
