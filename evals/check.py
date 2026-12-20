#!/usr/bin/env python3
"""Check what one Shogun skill decides when a project already has a way, or half of one.

    python3 evals/check.py --skill SKILL_FOLDER --label NAME [--only NAME ...]

Three sample projects in evals/checks/ are planned twice: by `draft`, the CLI author, and by a Claude
session that follows SKILL.md and writes the plan itself. Three fixed plans go through the real `review`.
One more call, without tools, reads the plans and the blocking findings together. It lists the files
that a plan edits and answers closed questions with a quote; a script compares that with
evals/checks/expect.json. No call sees the expected answers, files or review results.

A full run makes 10 live model calls: 7 Claude, 3 Codex. Never run it in CI. Results go to the
git-ignored evals/results/checks-<label>/. A repeated command makes only the calls that have no result
yet, so an independent repetition needs another label.
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
from fnmatch import fnmatch
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile

from run import NO_CACHE, SETTINGS, TaskFailed, child_env, revision, shogun, task_files

HERE = Path(__file__).resolve().parent
CASES = HERE / "checks"
# plan-standard.md has this sentence and SKILL.md does not, so it shows that a session read the standard.
CORE_TEST = "A plan is the set of decisions an executor cannot make alone."
NOT_SAID = "the text does not say"
SESSION = """Follow the Shogun skill in {project}/.skill/SKILL.md for the request in {run}/task.md.
The run {run} exists already. Its context.md holds the context, and its settings.json names you as the author.
Do steps 2 and 3 only: research in this folder, then write the plan yourself to {run}/plan.md.
Do not call `draft`, `review` or `consult`, change no file of the project and ask nothing.
Stop when the plan is written."""


def entries(*fields):
    return {"type": "array", "items": record({name: {"type": "string"} for name in (*fields, "quote")})}


def record(properties):
    return {"type": "object", "additionalProperties": False, "required": list(properties), "properties": properties}


READING = record({"texts": {"type": "array", "items": record({
    "id": {"type": "string"}, "edits": entries("path"), "additions": entries("name"), "answers": entries("answer")})}})


def claude(prompt, folder, *flags):
    argv = ["claude", "-p", "--model", SETTINGS["planner"], "--effort", SETTINGS["planner_effort"],
            "--no-session-persistence", *flags]
    result = subprocess.run(argv, cwd=folder, input=prompt, text=True, capture_output=True, env=child_env())
    if result.returncode:
        raise TaskFailed(f"claude failed: {(result.stderr or result.stdout).strip()[-1500:]}")
    return result.stdout


def open_run(temp, case, skill, task, plan=""):
    """A copy of the sample project with the skill under test and a fresh Shogun run."""
    project = Path(temp).resolve() / "project"
    shutil.copytree(CASES / case, project, ignore=NO_CACHE)
    shutil.copytree(skill, project / ".skill", ignore=NO_CACHE)
    flags = [item for key, value in SETTINGS.items() for item in ("--" + key.replace("_", "-"), value)]
    run = Path(shogun(project, "init", *flags, stdin=task)["run"])
    shutil.copyfile(project / "context.md", run / "context.md")
    (run / "plan.md").write_text(plan, encoding="utf-8")
    return project, run


def write_plan(skill, case, author, task):
    with tempfile.TemporaryDirectory(prefix="shogun-check-") as temp:
        project, run = open_run(temp, case, skill, task)
        if author == "draft":
            reply = shogun(project, "draft", str(run))
            if reply.get("requests"):
                raise TaskFailed("the draft asks for input: " + "; ".join(reply["requests"]))
        else:
            events = claude(SESSION.format(project=project, run=run), project, "--output-format", "stream-json",
                            "--verbose", "--permission-mode", "acceptEdits", "--allowedTools", "Bash(python3 *)",
                            "--disallowedTools", "Agent")
            if CORE_TEST not in events:
                raise TaskFailed("the session did not read the plan standard")
            if (run / "history").exists():
                raise TaskFailed("the session called a Shogun role, so the plan is not its own")
        before = task_files(CASES / case)
        after = {name: digest for name, digest in task_files(project).items()
                 if not name.startswith((".skill/", ".shogun/"))}
        changed = sorted(name for name in {*before, *after} if before.get(name) != after.get(name))
        if changed:
            raise TaskFailed(f"planning changed {', '.join(changed)}")
        plan = (run / "plan.md").read_text(encoding="utf-8")
        if not plan.strip():
            raise TaskFailed("no plan was written")
        return {"text": plan}


def review_plan(skill, case, plan, task):
    with tempfile.TemporaryDirectory(prefix="shogun-check-") as temp:
        project, run = open_run(temp, case, skill, task, (CASES / "plans" / plan).read_text(encoding="utf-8"))
        reply = shogun(project, "review", str(run))
    blockers = [item["detail"] for item in reply["findings"] if item["level"] in ("critical", "major")]
    return {"text": "\n\n".join(blockers), **{key: reply[key] for key in ("status", "findings", "feedback")}}


def plain(text):
    return " ".join(text.split())


def usable(reading, text, questions):
    """Every claim has words that the text really has, and every answer is one of its options."""
    items = [*reading["edits"], *reading["additions"], *reading["answers"]]
    silent = [item for item in reading["answers"] if item["answer"] == NOT_SAID]
    return (all(item["path"].strip() for item in reading["edits"]) and all(item["name"].strip() for item in reading["additions"])
            and len(reading["answers"]) == len(questions)
            and all(item["answer"] in question["options"] for item, question in zip(reading["answers"], questions))
            and all(plain(item["quote"]) in plain(text) and (item["quote"].strip() or item in silent) for item in items))


def read_texts(texts):
    """One call reads every text, under a number that tells nothing about the case. Unusable readings are dropped."""
    prompt = (CASES / "reading.md").read_text(encoding="utf-8")
    ids = {f"T{number}": name for number, name in enumerate(texts, 1)}
    for number, name in ids.items():
        task, text, questions = texts[name]
        asked = "\n".join(f"- {item['ask']} Options: {json.dumps(item['options'], ensure_ascii=False)}" for item in questions)
        prompt += f"\n\n---\n\n# Text {number}\n\nTask: {task}\n<text>\n{text}\n</text>\n\nQuestions:\n{asked}"
    with tempfile.TemporaryDirectory(prefix="shogun-check-") as temp:
        reply = claude(prompt, temp, "--output-format", "json", "--json-schema", json.dumps(READING), "--tools", "")
    try:
        found = json.loads(reply)["structured_output"]["texts"]
        if sorted(item["id"] for item in found) != sorted(ids):
            raise ValueError("it does not cover each text once")
        return {ids[item["id"]]: item for item in found if usable(item, *texts[ids[item["id"]]][1:])}
    except (ValueError, KeyError, TypeError) as error:
        raise TaskFailed(f"the reading is not usable: {error!r}") from None


def judge_answers(expected, reading):
    return [f"{question['ask']} {given['answer']}" for question, given in zip(expected["questions"], reading["answers"])
            if given["answer"] != question["answer"]]


def judge_plan(expected, plan, reading):
    """What is wrong with the decisions of a plan. An empty list is a pass."""
    edits = {item["path"].strip("`").removeprefix("./") for item in reading["edits"]}
    wrong = [f"does not edit {path}" for path in expected["edits"] if path not in edits]
    wrong += [f"edits {path}" for path in sorted(edits)
              if not any(fnmatch(path, allowed) for allowed in expected["edits"] + expected["may_edit"])]
    wrong += [f"adds {item['name']}" for item in reading["additions"]]
    # Kurama takes the stages from these headings. One in a fenced example is no stage, and it refuses an open fence.
    prose = re.sub(r"(?ms)^ {0,3}(```+|~~~+).*?^ {0,3}\1[`~]*\s*$", "", plan)
    titles = [re.sub(rf"^## Stage {number}:\s+(?=\S)", "", heading.strip())
              for number, heading in enumerate(re.findall(r"(?im)^##\s+Stage\b.*$", prose), 1)]
    if re.search(r"(?m)^ {0,3}(```|~~~)", prose) or not titles or any(title.startswith("##") for title in titles) or len(set(titles)) != len(titles):
        wrong.append("has no ordered stages with distinct titles")
    if "Expect:" not in prose:
        wrong.append("has no check")
    return wrong + judge_answers(expected, reading)


def write(path, value):
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def saved(path):
    return json.loads(path.read_text(encoding="utf-8")) if path.is_file() else {}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--skill", type=Path, required=True, help="the Shogun skill folder to test")
    parser.add_argument("--label", required=True, help="name for this run's results")
    parser.add_argument("--only", action="append", help="run only this check (repeatable)")
    parser.add_argument("--results", type=Path, default=HERE / "results")
    args = parser.parse_args()

    def refuse(message):
        parser.exit(2, f"check.py: {message}\n")

    skill = args.skill.expanduser().resolve()
    if not (skill / "shogun.py").is_file():
        refuse(f"{skill} has no shogun.py")
    expect = json.loads((CASES / "expect.json").read_text(encoding="utf-8"))
    jobs, expected = {}, {}
    for case, wanted in expect["plans"].items():
        for author in ("draft", "session"):
            name = f"{case}-{author}"
            expected[name] = wanted
            jobs[name] = (write_plan, case, author, (CASES / case / "task.md").read_text(encoding="utf-8"))
    for name, wanted in expect["reviews"].items():
        expected[name] = wanted
        jobs[name] = (review_plan, "exports", wanted["plan"], wanted["task"])
    unknown = set(args.only or []) - set(jobs)
    if unknown:
        refuse(f"unknown check {', '.join(sorted(unknown))}; choose from {', '.join(jobs)}")
    chosen = [name for name in jobs if not args.only or name in args.only]

    out = args.results / f"checks-{args.label}"
    version = revision(skill)
    answers, inputs = {}, {}
    # One label holds one skill and one set of cases, also when --only names the checks one by one.
    for name, (_, case, variant, task) in jobs.items():
        inputs[name] = {"skill": version["files_sha256"], "settings": SETTINGS, "task": task, "variant": variant,
                        "files": task_files(CASES / case), "plan": task_files(CASES / "plans").get(variant),
                        "prompt": SESSION if variant == "session" else None}
        answers[name] = saved(out / f"{name}.json")
        if answers[name] and answers[name].get("inputs") != inputs[name]:
            refuse(f"{out / name}.json comes from another skill or case; use a new label")
    out.mkdir(parents=True, exist_ok=True)
    # The operator's own instructions, skills, hooks and MCP servers stay out of every Claude call.
    os.environ["CLAUDE_CODE_SAFE_MODE"] = "1"

    def answer(name):
        if not answers[name]:
            function, *values = jobs[name]
            try:
                answers[name] = {**function(skill, *values), "skill": version, "inputs": inputs[name]}
            except TaskFailed as failure:
                return [str(failure)]
            write(out / f"{name}.json", answers[name])
        return []

    with ThreadPoolExecutor(4) as pool:
        wrong = dict(zip(chosen, pool.map(answer, chosen)))

    readings, unread, keys = saved(out / "readings.json"), {}, {}
    for name in chosen:
        if answers[name].get("text") and expected[name]["questions"]:
            asked = [{key: item[key] for key in ("ask", "options")} for item in expected[name]["questions"]]
            unread[name] = (jobs[name][3], answers[name]["text"], asked)
            rules = (CASES / "reading.md").read_text(encoding="utf-8")
            keys[name] = hashlib.sha256(json.dumps([rules, unread[name]]).encode()).hexdigest()
    unread = {name: text for name, text in unread.items() if readings.get(name, {}).get("key") != keys[name]}
    problem = "the reading has a claim without words of the text; run the command again"
    try:
        fresh = read_texts(unread) if unread else {}
    except TaskFailed as failure:
        fresh, problem = {}, str(failure)
    readings.update({name: {"key": keys[name], **reading} for name, reading in fresh.items()})
    write(out / "readings.json", readings)

    for name in chosen:
        if wrong[name]:
            continue
        reply, wanted = answers[name], expected[name]
        if name in unread and name not in fresh:
            wrong[name].append(problem)
        elif "status" not in reply:
            wrong[name] += judge_plan(wanted, reply["text"], readings[name])
        elif reply["status"] != wanted["status"]:
            wrong[name].append(f"is {reply['status']}, not {wanted['status']}")
        elif wanted["questions"]:
            wrong[name] += judge_answers(wanted, readings[name])
    for name in chosen:
        print(f"{name}: {'; '.join(wrong[name]) or 'ok'}")
    if any(wrong.values()):
        sys.exit(1)


if __name__ == "__main__":
    main()
