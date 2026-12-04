#!/usr/bin/env python3
"""Draft each sample task with one Shogun skill and ask a fresh reader what is still unclear.

    python3 evals/run.py --skill SKILL_FOLDER --label NAME [--task NAME ...]
    make eval SKILL=SKILL_FOLDER LABEL=NAME

Each run makes live model calls: one draft and one fresh read per sample task (4 for the two
tasks). Never run it in CI. Results go to the git-ignored evals/results/<label>/<task>/. Each
task folder is reserved before the first call and never overwritten: to repeat a task, move its
folder away and pass --task. Any label other than the baseline runs only after a valid baseline
has been recorded from the same task files.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

HERE = Path(__file__).resolve().parent
SETTINGS = {"planner": "claude-opus-5-5", "planner_effort": "xhigh",
            "reviewer": "gpt-6.2-astra", "reviewer_effort": "xhigh"}
LABEL = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")
READER_SCHEMA = {"type": "object", "additionalProperties": False, "required": ["questions"],
                 "properties": {"questions": {"type": "array", "items": {"type": "string"}}}}


class TaskFailed(Exception):
    """A step failed; the task is recorded as invalid with this reason."""


def child_env():
    # Pinned settings must not be overridden by the caller's Shogun or effort variables.
    return {key: value for key, value in os.environ.items()
            if key != "CLAUDE_CODE_EFFORT_LEVEL" and not key.startswith("SHOGUN_")}


def shogun(project, *args, stdin=None):
    result = subprocess.run([sys.executable, str(project / ".skill" / "shogun.py"), *args],
                            cwd=project, input=stdin, text=True, capture_output=True, env=child_env())
    if result.returncode:
        raise TaskFailed(f"shogun {args[0]} failed: {result.stderr.strip()[-1500:]}")
    return json.loads(result.stdout)


def task_files(task):
    """SHA-256 of every file the drafter receives from a sample task."""
    return {path.relative_to(task).as_posix(): hashlib.sha256(path.read_bytes()).hexdigest()
            for path in sorted(task.rglob("*")) if path.is_file() and "__pycache__" not in path.parts}


def revision(skill):
    """The skill under test: its Git commit, whether it has local changes, and a file hash."""
    digest = hashlib.sha256()
    for path in sorted(p for p in skill.rglob("*") if p.is_file() and "__pycache__" not in p.parts):
        digest.update(str(path.relative_to(skill)).encode() + b"\0" + path.read_bytes() + b"\0")
    def git(*args):
        result = subprocess.run(["git", "-C", str(skill), *args], capture_output=True, text=True)
        return result.stdout.strip() if result.returncode == 0 else None
    return {"folder": str(skill), "git": git("rev-parse", "HEAD"),
            "dirty": bool(git("status", "--porcelain", "--", ".")), "files_sha256": digest.hexdigest()}


def fresh_read(task_text, plan, folder):
    """Ask a reader with no tools and an empty folder which questions the plan leaves open."""
    prompt = ((HERE / "fresh-reader.md").read_text(encoding="utf-8")
              + "\n\n# Task\n\n" + task_text + "\n\n# Plan\n\n" + plan)
    argv = ["claude", "-p", "--model", SETTINGS["planner"], "--effort", SETTINGS["planner_effort"],
            "--output-format", "json", "--json-schema", json.dumps(READER_SCHEMA),
            "--tools", "", "--no-session-persistence"]
    folder.mkdir()
    result = subprocess.run(argv, cwd=folder, input=prompt, text=True, capture_output=True, env=child_env())
    sha = hashlib.sha256(prompt.encode("utf-8")).hexdigest()
    if result.returncode:
        raise TaskFailed(f"fresh reader failed: {(result.stderr or result.stdout).strip()[-1500:]}")
    try:
        questions = json.loads(result.stdout)["structured_output"]["questions"]
    except (ValueError, KeyError, TypeError):
        raise TaskFailed("fresh reader returned no questions array") from None
    if not isinstance(questions, list) or not all(isinstance(q, str) and q.strip() for q in questions):
        raise TaskFailed("fresh reader returned an invalid questions array")
    return sha, result.stdout, questions


def run_task(task, skill, out):
    record = {"task": task.name, "requested_settings": SETTINGS, "valid": False, "calls": 0,
              "task_files": task_files(task)}
    plan = ""
    with tempfile.TemporaryDirectory(prefix="shogun-eval-") as temp:
        project = Path(temp) / "project"
        shutil.copytree(task, project, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copytree(skill, project / ".skill", ignore=shutil.ignore_patterns("__pycache__"))
        task_text = (task / "task.md").read_text(encoding="utf-8")
        record["task_text"] = task_text
        try:
            flags = [item for key, value in SETTINGS.items()
                     for item in ("--" + key.replace("_", "-"), value)]
            run = Path(shogun(project, "init", *flags, stdin=task_text)["run"])
            shutil.copyfile(task / "context.md", run / "context.md")  # replaces the seeded file
            record["calls"] += 1
            shogun(project, "draft", str(run))
            status = shogun(project, "status", str(run))
            plan = (run / "plan.md").read_text(encoding="utf-8")
            drafts = sorted((run / "history").glob("draft-*.json"))
            record["draft_fingerprint"] = drafts[-1].stem.split("-", 1)[1] if drafts else None
            if not plan.strip() or status.get("requests"):
                raise TaskFailed("the draft has no plan or asks for input: "
                                 + "; ".join(status.get("requests") or ["empty plan.md"]))
            record["calls"] += 1
            sha, raw, questions = fresh_read(task_text, plan, Path(temp) / "reader")
            record.update(valid=True, reader_input_sha256=sha, questions=questions)
            (out / "reader-response.json").write_text(raw, encoding="utf-8")
        except TaskFailed as failure:
            record["reason"] = str(failure)
    (out / "plan.md").write_text(plan, encoding="utf-8")
    return record


def records(results, label, tasks):
    """Each task's record for a label, or None when it was not recorded."""
    found = {}
    for task in tasks:
        path = results / label / task.name / "record.json"
        found[task.name] = json.loads(path.read_text(encoding="utf-8")) if path.is_file() else None
    return found


def reserve(results, label, selected):
    """Create each selected task's result folder before any call, so no other run writes there."""
    (results / label).mkdir(parents=True, exist_ok=True)
    reserved = []
    for task in selected:
        out = results / label / task.name
        try:
            out.mkdir()
        except FileExistsError:
            for folder in reserved:
                folder.rmdir()
            return out
        reserved.append(out)
    return None


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skill", type=Path, required=True, help="the Shogun skill folder to test")
    parser.add_argument("--label", required=True, help="name for this run's results")
    parser.add_argument("--baseline", default="baseline", help="label of the reference run")
    parser.add_argument("--task", action="append", help="run only this sample task (repeatable)")
    parser.add_argument("--tasks", type=Path, default=HERE / "tasks")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()
    for name in ("label", "baseline"):
        if not LABEL.fullmatch(getattr(args, name)):
            parser.exit(2, f"run.py: --{name} takes letters, digits, '.', '_' or '-', "
                           "starting with a letter or digit\n")
    skill = args.skill.expanduser().resolve()
    if not (skill / "shogun.py").is_file():
        parser.exit(2, f"run.py: {skill} has no shogun.py\n")
    tasks = sorted(path for path in args.tasks.iterdir() if (path / "task.md").is_file())
    if args.task:
        unknown = set(args.task) - {task.name for task in tasks}
        if unknown:
            parser.exit(2, f"run.py: unknown task {', '.join(sorted(unknown))}\n")
    selected = [task for task in tasks if not args.task or task.name in args.task]
    if args.label != args.baseline:
        baseline, bad = records(args.results, args.baseline, tasks), []
        for task in tasks:
            found = baseline[task.name] or {}
            if not found.get("valid"):
                bad.append(f"{task.name}: {found.get('reason', 'not recorded')}")
            elif found.get("task_files") != task_files(task):
                bad.append(f"{task.name}: recorded from other task files")
        if bad:
            parser.exit(2, f"run.py: record a valid '{args.baseline}' run of the current sample tasks first; "
                           f"no calls were made. Invalid, missing or outdated: {'; '.join(bad)}\n")
    taken = reserve(args.results, args.label, selected)
    if taken:
        parser.exit(2, f"run.py: {taken} already exists; move it away to run again\n")
    summary = {"label": args.label, "skill": revision(skill), "tasks": {}}
    for task in selected:
        out = args.results / args.label / task.name
        record = run_task(task, skill, out)
        record["skill"] = summary["skill"]
        (out / "record.json").write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n",
                                         encoding="utf-8")
        summary["tasks"][task.name] = {key: record.get(key) for key in ("valid", "reason", "calls")}
        summary["tasks"][task.name]["questions"] = len(record.get("questions", []))
    print(json.dumps(summary, indent=2, ensure_ascii=False))
    if not all(task["valid"] for task in summary["tasks"].values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
