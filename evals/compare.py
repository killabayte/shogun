#!/usr/bin/env python3
"""A blind side-by-side sheet of two eval runs, and the result once the user has judged it.

    python3 evals/compare.py BASELINE CANDIDATE           # write the sheet
    python3 evals/compare.py BASELINE CANDIDATE --reveal  # read the verdicts, show the result

Both runs must hold a valid record and a plan for every sample task, drafted from the same task
files, each run by one skill version.
For each task the sheet shows the two plans as X and Y, assigned at random, each with the
number of questions a fresh reader asked. Which run is X stays in a separate mapping file.
The user completes the verdict lines at the end of the sheet, one per task: "X better",
"Y better" or "same", followed by one sentence. Only the lines below the sheet's verdict
marker are read. The result is:

    pass           the candidate is better on at least one task and no worse on the other
    user decision  every task is "same"; the user decides (question counts are information only)
    fail           the baseline is better on any task
"""
import argparse
import hashlib
import json
from pathlib import Path
import random
import re
import secrets
import sys

HERE = Path(__file__).resolve().parent
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
VERDICT_LINE = re.compile(r"Verdict for ([^:]+):(.*)")
CHOICE = re.compile(r"(X better|Y better|same)\b(.*)", re.IGNORECASE)


class Refused(Exception):
    """The runs cannot be compared, for the reason given. run.py uses the same checks."""


def fail(message):
    raise Refused(message)


def reader_prompt(task_text, plan):
    """Exactly what the fresh reader receives: the fixed prompt, the task and the plan."""
    return ((HERE / "fresh-reader.md").read_text(encoding="utf-8")
            + "\n\n# Task\n\n" + task_text + "\n\n# Plan\n\n" + plan)


def sample_tasks(folder):
    names = sorted(path.name for path in folder.iterdir() if (path / "task.md").is_file()) \
        if folder.is_dir() else []
    if not names:
        fail(f"no sample tasks in {folder}")
    return names


def fingerprint(folder):
    """Identifies a task's saved result, so a sheet is only revealed against the runs it showed."""
    digest = hashlib.sha256()
    for name in ("record.json", "plan.md"):
        digest.update(name.encode() + b"\0" + (folder / name).read_bytes() + b"\0")
    return digest.hexdigest()


def load(results, label, tasks):
    folder = results / label
    extra = sorted({path.parent.name for path in folder.glob("*/record.json")} - set(tasks))
    if extra:
        fail(f"{label} has results for tasks that are not sample tasks: {', '.join(extra)}")
    runs = {}
    for task in tasks:
        path = folder / task
        if not ((path / "record.json").is_file() and (path / "plan.md").is_file()):
            fail(f"{label}/{task} is not recorded; run it before comparing")
        record = json.loads((path / "record.json").read_text(encoding="utf-8"))
        if not record.get("valid"):
            fail(f"{label}/{task} is invalid ({record.get('reason', 'no reason recorded')}); "
                 "rerun it before comparing")
        plan = (path / "plan.md").read_text(encoding="utf-8")
        if not plan.strip() or not isinstance(record.get("questions"), list):
            fail(f"{label}/{task} has an empty plan or no questions list; rerun it before comparing")
        files = record.get("task_files")
        if not files:
            fail(f"{label}/{task} has no task_files, so its inputs cannot be checked")
        if hashlib.sha256(record.get("task_text", "").encode("utf-8")).hexdigest() != files.get("task.md"):
            fail(f"{label}/{task}: the recorded task text does not match its task.md hash")
        reader_input = reader_prompt(record["task_text"], plan).encode("utf-8")
        if hashlib.sha256(reader_input).hexdigest() != record.get("reader_input_sha256"):
            fail(f"{label}/{task}: the saved plan is not the one the fresh reader judged")
        runs[task] = (record, plan, fingerprint(path))
    versions = {(record.get("skill") or {}).get("files_sha256") for record, _, _ in runs.values()}
    if len(versions) != 1 or None in versions:
        fail(f"{label} mixes skill versions across tasks, or does not record one; rerun it under a new label")
    return runs


def check_inputs(baseline, candidate, base, cand):
    for task in base:
        ours, theirs = base[task][0]["task_files"], cand[task][0]["task_files"]
        if ours != theirs:
            differ = sorted(name for name in set(ours) | set(theirs) if ours.get(name) != theirs.get(name))
            fail(f"{baseline} and {candidate} drafted {task} from different task files "
                 f"({', '.join(differ)}); rerun one of them")


def classify(outcomes):
    """Outcomes per task are 'candidate', 'baseline' or 'same'."""
    if "baseline" in outcomes:
        return "fail"
    if "candidate" in outcomes:
        return "pass"
    return "user decision"


def write_sheet(names, base, cand, sheet, mapping_file):
    nonce = secrets.token_hex(16)
    mapping = {"baseline": names[0], "candidate": names[1], "nonce": nonce, "tasks": {},
               "records": {"baseline": {}, "candidate": {}}}
    parts = ["# Blind comparison\n\n",
             "Read each task and its two plans. Which run wrote which plan is hidden. The fresh "
             "reader's question count is information only. Record your verdicts at the end of this file.\n"]
    for task in base:
        roles = ["baseline", "candidate"]
        random.SystemRandom().shuffle(roles)
        runs = {"baseline": base[task], "candidate": cand[task]}
        mapping["tasks"][task] = {letter: names[0 if role == "baseline" else 1]
                                  for letter, role in zip("XY", roles)}
        for role in ("baseline", "candidate"):
            mapping["records"][role][task] = runs[role][2]
        parts.append(f"\n---\n\n## Task {task}\n\n{base[task][0].get('task_text', '').strip()}\n")
        for letter, role in zip("XY", roles):
            record, plan, _ = runs[role]
            parts.append(f"\n---\n\n### Plan {letter} for {task} (the fresh reader asked "
                         f"{len(record['questions'])} questions)\n\n{plan.strip()}\n")
    parts.append("\n---\n\n## Your verdicts\n\nComplete each line with `X better`, `Y better` or `same`, "
                 "then one sentence that explains it. Only the lines below the marker are read.\n\n"
                 f"<!-- verdicts {nonce} -->\n")
    parts.extend(f"Verdict for {task}: \n" for task in base)
    try:
        with mapping_file.open("x", encoding="utf-8") as handle:
            handle.write(json.dumps(mapping, indent=2) + "\n")
        with sheet.open("x", encoding="utf-8") as handle:
            handle.write("".join(parts))
    except FileExistsError as error:
        fail(f"{error.filename} already exists; judge the sheet, or remove the sheet and its mapping to start over")


def read_verdicts(text, nonce, tasks):
    marker = f"<!-- verdicts {nonce} -->"
    if text.count(marker) != 1:
        fail("the verdict marker at the end of the sheet is missing or repeated; restore it")
    answers = {}
    for line in text.split(marker, 1)[1].splitlines():
        found = VERDICT_LINE.fullmatch(line.strip())
        if not found:
            continue
        task = found.group(1).strip()
        if task not in tasks:
            fail(f"a verdict line names {task}, which is not on this sheet")
        if task in answers:
            fail(f"more than one verdict line for {task}")
        answers[task] = found.group(2).strip()
    chosen = {}
    for task in tasks:
        found = CHOICE.fullmatch(answers.get(task, ""))
        reason = found.group(2).strip(" \t-—:.,;") if found else ""
        if not reason:
            fail(f"complete the verdict line for {task}: X better, Y better or same, then one sentence")
        chosen[task] = (found.group(1).lower(), reason)
    return chosen


def reveal(names, base, cand, tasks, sheet, mapping_file):
    mapping = json.loads(mapping_file.read_text(encoding="utf-8"))
    if (mapping.get("baseline"), mapping.get("candidate")) != names:
        fail(f"{mapping_file} belongs to {mapping.get('baseline')} and {mapping.get('candidate')}, "
             f"not {names[0]} and {names[1]}")
    if sorted(mapping.get("tasks", {})) != tasks:
        fail("the sheet covers other tasks than the current sample tasks; write a new sheet")
    for role, runs in (("baseline", base), ("candidate", cand)):
        for task in tasks:
            if mapping["records"][role].get(task) != runs[task][2]:
                fail(f"{names[0 if role == 'baseline' else 1]}/{task} changed after the sheet was written; "
                     "remove the sheet and its mapping and write a new one")
    chosen = read_verdicts(sheet.read_text(encoding="utf-8"), mapping["nonce"], tasks)
    lines, outcomes = [], []
    for task in tasks:
        choice, reason = chosen[task]
        letters = mapping["tasks"][task]
        winner = letters["X"] if choice == "x better" else letters["Y"] if choice == "y better" else None
        outcome = "same" if winner is None else "candidate" if winner == names[1] else "baseline"
        outcomes.append(outcome)
        lines.append(f"{task}: X = {letters['X']}, Y = {letters['Y']}; verdict {choice} -> {outcome} "
                     f"({reason}); fresh-reader questions {names[0]} {len(base[task][0]['questions'])}, "
                     f"{names[1]} {len(cand[task][0]['questions'])}")
    return lines, classify(outcomes)


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("baseline")
    parser.add_argument("candidate")
    parser.add_argument("--reveal", action="store_true", help="read the verdicts and print the result")
    parser.add_argument("--tasks", type=Path, default=HERE / "tasks")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()
    try:
        compare(args)
    except Refused as error:
        sys.exit(f"compare.py: {error}")


def compare(args):
    names = (args.baseline, args.candidate)
    if not all(LABEL.fullmatch(name) for name in names):
        fail("labels are letters, digits, '.', '_' or '-', starting with a letter or digit")
    folders = [args.results / name for name in names]
    if args.baseline.lower() == args.candidate.lower() or (
            all(folder.exists() for folder in folders) and folders[0].samefile(folders[1])):
        fail("compare two different runs")
    tasks = sample_tasks(args.tasks)
    base, cand = load(args.results, args.baseline, tasks), load(args.results, args.candidate, tasks)
    check_inputs(args.baseline, args.candidate, base, cand)
    name = f"compare-{args.baseline}-{args.candidate}"
    sheet, mapping_file = args.results / f"{name}.md", args.results / f"{name}.mapping.json"
    if args.reveal:
        if not (sheet.is_file() and mapping_file.is_file()):
            fail(f"write the sheet first: python3 evals/compare.py {args.baseline} {args.candidate}")
        lines, result = reveal(names, base, cand, tasks, sheet, mapping_file)
        print("\n".join(lines + [f"Result: {result}"]))
        return
    if sheet.exists() or mapping_file.exists():
        fail(f"{sheet.name} or its mapping already exists; judge the sheet, or remove both to start over")
    write_sheet(names, base, cand, sheet, mapping_file)
    print(f"Sheet: {sheet}\nMapping (do not open before judging): {mapping_file}")


if __name__ == "__main__":
    main()
