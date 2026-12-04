import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "shogun"
RUNNER = ROOT / "evals" / "run.py"
COMPARE = ROOT / "evals" / "compare.py"
# A stand-in for `claude -p`: a draft or a fresh read, chosen by the requested JSON schema.
FAKE = '''#!/usr/bin/env python3
import hashlib, json, os, sys
from pathlib import Path
base = Path(os.environ["EVAL_FIXTURE"])
prompt = sys.stdin.read()
argv = sys.argv[1:]
kind = "reader" if "questions" in argv[argv.index("--json-schema") + 1] else "draft"
task = next(name for name in ("TASK-ONE", "TASK-TWO") if name in prompt)
files = sorted(str(path.relative_to(".")) for path in Path(".").rglob("*")
               if path.is_file() and ".shogun" not in path.parts)
skill_md = Path(".skill/SKILL.md")
skill_sha = hashlib.sha256(skill_md.read_bytes()).hexdigest() if skill_md.is_file() else None
with (base / "calls").open("a") as log:
    print(json.dumps({"kind": kind, "task": task, "argv": argv, "prompt": prompt, "files": files,
                      "skill_md": skill_sha}), file=log)
nested = os.environ.get("EVAL_NESTED")
if nested and kind == "draft" and task == "TASK-ONE" and not (base / "nested.json").exists():
    import subprocess
    result = subprocess.run(json.loads(nested), capture_output=True, text=True)
    (base / "nested.json").write_text(json.dumps({"code": result.returncode, "stderr": result.stderr}))
if kind == "draft" and task == "TASK-ONE":
    for path in json.loads(os.environ.get("EVAL_EDIT", "[]")):
        Path(path).write_text(Path(path).read_text() + " Edited during the run.")
fixture = json.loads((base / "fixture.json").read_text())[task][kind]
print(json.dumps({"subtype": "success", "structured_output": fixture}))
'''


class EvalKitTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "bin").mkdir()
        fake = self.root / "bin" / "claude"
        fake.write_text(FAKE)
        fake.chmod(0o700)
        self.tasks = self.root / "tasks"
        for name, marker, extra in [("t1", "TASK-ONE", "app.py"), ("t2", "TASK-TWO", "brief.md")]:
            folder = self.tasks / name
            folder.mkdir(parents=True)
            (folder / "task.md").write_text(f"{marker}: change something.")
            (folder / "context.md").write_text("Work only from this task and its files. Do not consult "
                                               "other plans or earlier outputs.")
            (folder / extra).write_text("fixture")
        self.results = self.root / "results"
        self.env = {**os.environ, "PATH": str(self.root / "bin") + os.pathsep + os.environ["PATH"],
                    "EVAL_FIXTURE": str(self.root), "CLAUDE_CODE_EFFORT_LEVEL": "low",
                    "SHOGUN_PLANNER": "someone-else"}
        self.fixture({})

    def fixture(self, overrides, plans=("Plan text one", "Plan text two"), questions=(["Q1?"], ["Q2?", "Q3?"])):
        data = {}
        for marker, plan, asked in zip(("TASK-ONE", "TASK-TWO"), plans, questions):
            data[marker] = {"draft": {"plan": plan, "message": "Drafted", "requests": []},
                            "reader": {"questions": list(asked)}}
            data[marker].update(overrides.get(marker, {}))
        (self.root / "fixture.json").write_text(json.dumps(data))

    def calls(self):
        path = self.root / "calls"
        return [json.loads(line) for line in path.read_text().splitlines()] if path.exists() else []

    def runner_argv(self, label, *extra, skill=SKILL):
        return [sys.executable, str(RUNNER), "--skill", str(skill), "--label", label,
                "--tasks", str(self.tasks), "--results", str(self.results), *extra]

    def runner(self, label, *extra, ok=True, skill=SKILL):
        result = subprocess.run(self.runner_argv(label, *extra, skill=skill), env=self.env,
                                capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return result

    def compare(self, *args):
        return subprocess.run([sys.executable, str(COMPARE), *args, "--tasks", str(self.tasks),
                               "--results", str(self.results)], env=self.env, capture_output=True, text=True)

    def judge(self, sheet, verdicts):
        """Fill the verdict lines below the marker, as the user would."""
        head, marker, tail = sheet.read_text().rpartition("<!-- verdicts ")
        lines = []
        for line in tail.splitlines():
            for task, verdict in verdicts.items():
                if line.startswith(f"Verdict for {task}:"):
                    line = f"Verdict for {task}: {verdict}"
            lines.append(line)
        sheet.write_text(head + marker + "\n".join(lines) + "\n")

    def task_hashes(self, name):
        return {path.name: hashlib.sha256(path.read_bytes()).hexdigest() for path in (self.tasks / name).iterdir()}

    def test_runner_isolates_each_task_and_records_the_reader(self):
        self.runner("baseline")
        calls = self.calls()
        self.assertEqual([(c["kind"], c["task"]) for c in calls],
                         [("draft", "TASK-ONE"), ("reader", "TASK-ONE"), ("draft", "TASK-TWO"), ("reader", "TASK-TWO")])
        draft, reader = calls[0], calls[1]
        skill_files = {".skill/" + str(p.relative_to(SKILL)) for p in SKILL.rglob("*")
                       if p.is_file() and "__pycache__" not in p.parts}
        self.assertEqual(set(draft["files"]), {"task.md", "context.md", "app.py"} | skill_files)
        exchange = json.loads(draft["prompt"].rsplit("\n", 1)[-1])
        self.assertIn("Work only from this task and its files.", exchange["current"]["documents"]["context.md"])
        self.assertEqual(draft["argv"][draft["argv"].index("--model") + 1], "claude-opus-5-5")
        self.assertEqual(draft["argv"][draft["argv"].index("--effort") + 1], "xhigh")
        self.assertEqual(reader["files"], [])
        self.assertEqual(reader["argv"][reader["argv"].index("--tools") + 1], "")
        self.assertIn("# Plan\n\nPlan text one", reader["prompt"])
        record = json.loads((self.results / "baseline" / "t1" / "record.json").read_text())
        self.assertTrue(record["valid"])
        self.assertEqual(record["questions"], ["Q1?"])
        self.assertEqual(record["reader_input_sha256"], hashlib.sha256(reader["prompt"].encode()).hexdigest())
        self.assertTrue(record["draft_fingerprint"])
        self.assertEqual(record["requested_settings"]["planner"], "claude-opus-5-5")
        self.assertTrue(record["skill"]["files_sha256"])
        self.assertEqual(record["task_files"], self.task_hashes("t1"))
        self.assertEqual((self.results / "baseline" / "t1" / "plan.md").read_text(), "Plan text one")
        self.assertIn("Q1?", (self.results / "baseline" / "t1" / "reader-response.json").read_text())

    def test_invalid_baseline_blocks_comparison_and_candidates(self):
        self.fixture({"TASK-TWO": {"draft": {"plan": "", "message": "Blocked", "requests": ["Need the brief"]}}})
        self.assertEqual(self.runner("baseline", ok=False).returncode, 1)
        self.assertEqual([(c["kind"], c["task"]) for c in self.calls()],
                         [("draft", "TASK-ONE"), ("reader", "TASK-ONE"), ("draft", "TASK-TWO")])
        record = json.loads((self.results / "baseline" / "t2" / "record.json").read_text())
        self.assertFalse(record["valid"])
        self.assertIn("Need the brief", record["reason"])
        self.fixture({})
        before = len(self.calls())
        result = self.runner("candidate", ok=False)
        self.assertIn("record a usable 'baseline' run", result.stderr)
        self.assertEqual(len(self.calls()), before)
        (self.results / "candidate").mkdir()
        shutil.copytree(self.results / "baseline" / "t1", self.results / "candidate" / "t1")
        result = self.compare("baseline", "candidate")
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("baseline/t2 is invalid", result.stderr)

    def test_blind_sheet_and_the_three_results(self):
        self.runner("baseline")
        self.fixture({}, plans=("Revised plan one", "Revised plan two"), questions=([], ["Q2?"]))
        self.runner("candidate")
        self.assertEqual(self.compare("baseline", "candidate").returncode, 0)
        sheet = self.results / "compare-baseline-candidate.md"
        mapping = json.loads((self.results / "compare-baseline-candidate.mapping.json").read_text())
        text = sheet.read_text()
        for plan in ["Plan text one", "Plan text two", "Revised plan one", "Revised plan two"]:
            self.assertIn(plan, text)
        self.assertNotIn("baseline", text)
        self.assertNotIn("candidate", text)
        self.assertEqual({mapping["tasks"]["t1"]["X"], mapping["tasks"]["t1"]["Y"]}, {"baseline", "candidate"})
        self.assertIn("compare-baseline-candidate.md or its mapping already exists", self.compare("baseline", "candidate").stderr)
        self.assertIn("complete the verdict line", self.compare("baseline", "candidate", "--reveal").stderr)

        def letter(task, label):
            return "X" if mapping["tasks"][task]["X"] == label else "Y"

        def judge(t1, t2):
            sheet.write_text(text)
            self.judge(sheet, {"t1": f"{t1} - one sentence.", "t2": f"{t2} - one sentence."})
            result = self.compare("baseline", "candidate", "--reveal")
            self.assertEqual(result.returncode, 0, result.stderr)
            return result.stdout.strip().splitlines()[-1]

        self.assertEqual(judge(f"{letter('t1', 'candidate')} better", "same"), "Result: pass")
        self.assertEqual(judge("same", "same"), "Result: user decision")  # candidate asked fewer on both
        self.assertEqual(judge(f"{letter('t1', 'candidate')} better", f"{letter('t2', 'baseline')} better"),
                         "Result: fail")
        self.assertIn("fresh-reader questions baseline 1, candidate 0",
                      self.compare("baseline", "candidate", "--reveal").stdout)

    def test_existing_results_are_never_overwritten(self):
        self.runner("baseline")
        before = len(self.calls())
        self.assertIn("already exists", self.runner("baseline", ok=False).stderr)
        self.assertEqual(len(self.calls()), before)
        shutil.move(str(self.results / "baseline" / "t2"), str(self.root / "t2-attempt-1"))
        self.runner("baseline", "--task", "t2")
        self.assertEqual([(c["kind"], c["task"]) for c in self.calls()[before:]],
                         [("draft", "TASK-TWO"), ("reader", "TASK-TWO")])
        self.assertTrue(json.loads((self.results / "baseline" / "t1" / "record.json").read_text())["valid"])
        self.assertIn("unknown task", self.runner("baseline", "--task", "t9", ok=False).stderr)


    def test_comparison_needs_every_task_from_the_same_files(self):
        self.runner("baseline")
        for label in ("only-a", "only-b"):
            shutil.copytree(self.results / "baseline" / "t1", self.results / label / "t1")
        self.assertIn("only-a/t2 is not recorded", self.compare("only-a", "only-b").stderr)
        self.assertIn("only-a/t2 is not recorded", self.compare("baseline", "only-a").stderr)
        shutil.copytree(self.results / "baseline" / "t1", self.results / "only-a" / "t9")
        self.assertIn("not sample tasks: t9", self.compare("only-a", "baseline").stderr)
        original = (self.tasks / "t2" / "context.md").read_text()
        (self.tasks / "t2" / "context.md").write_text(original + " Changed.")
        before = len(self.calls())
        result = self.runner("candidate", ok=False)
        self.assertIn("'baseline' was recorded from other task files (t2); no calls were made", result.stderr)
        self.assertEqual(len(self.calls()), before)
        self.assertFalse((self.results / "candidate").exists())
        (self.tasks / "t2" / "context.md").write_text(original)
        self.runner("candidate")
        record_file = self.results / "candidate" / "t2" / "record.json"
        record = json.loads(record_file.read_text())
        record["task_files"]["context.md"] = "0" * 64
        record_file.write_text(json.dumps(record))
        result = self.compare("baseline", "candidate")
        self.assertIn("drafted t2 from different task files (context.md)", result.stderr)
        self.assertFalse((self.results / "compare-baseline-candidate.md").exists())
        record["task_files"]["context.md"] = self.task_hashes("t2")["context.md"]
        record["task_text"] = "TASK-TWO: a request the planner never received."
        record_file.write_text(json.dumps(record))
        self.assertIn("candidate/t2: the recorded task text does not match", self.compare("baseline", "candidate").stderr)

    def test_one_snapshot_feeds_the_record_and_the_draft(self):
        original = {name: (self.tasks / "t1" / name).read_text() for name in ("task.md", "context.md")}
        hashes = self.task_hashes("t1")
        self.env["EVAL_EDIT"] = json.dumps([str(self.tasks / "t1" / name) for name in original])
        self.runner("baseline")
        record = json.loads((self.results / "baseline" / "t1" / "record.json").read_text())
        self.assertEqual(record["task_files"], hashes)
        self.assertEqual(record["task_text"], original["task.md"])
        reader = self.calls()[1]
        self.assertIn(original["task.md"] + "\n\n# Plan", reader["prompt"])

    def test_a_failed_reader_keeps_its_evidence(self):
        self.fixture({"TASK-ONE": {"reader": {"answers": ["not questions"]}}})
        self.assertEqual(self.runner("baseline", ok=False).returncode, 1)
        folder = self.results / "baseline" / "t1"
        record = json.loads((folder / "record.json").read_text())
        self.assertFalse(record["valid"])
        self.assertEqual(record["calls"], 2)
        self.assertIn("no questions array", record["reason"])
        self.assertEqual(record["reader_input_sha256"],
                         hashlib.sha256(self.calls()[1]["prompt"].encode()).hexdigest())
        self.assertIn("not questions", (folder / "reader-response.json").read_text())

    def test_the_baseline_needs_its_plans_and_one_skill_version(self):
        self.runner("baseline")
        plan = self.results / "baseline" / "t2" / "plan.md"
        plan.unlink()
        before = len(self.calls())
        self.assertIn("baseline/t2 is not recorded", self.runner("candidate", ok=False).stderr)
        self.assertEqual(len(self.calls()), before)
        self.assertFalse((self.results / "candidate").exists())
        plan.write_text("  \n")
        self.assertIn("baseline/t2 has an empty plan", self.runner("candidate", ok=False).stderr)
        self.assertIn("baseline/t2 has an empty plan", self.compare("baseline", "other").stderr)
        plan.write_text("Plan text two")
        changed = self.root / "changed-skill"
        shutil.copytree(SKILL, changed, ignore=shutil.ignore_patterns("__pycache__"))
        (changed / "SKILL.md").write_text((changed / "SKILL.md").read_text() + "\nA later edit.\n")
        self.runner("candidate", "--task", "t1", skill=changed)
        before = len(self.calls())
        result = self.runner("candidate", "--task", "t2", ok=False)
        self.assertIn("candidate already holds results from another version of the skill (t1)", result.stderr)
        self.assertEqual(json.loads((self.results / "candidate" / "skill.json").read_text())["files_sha256"],
                         json.loads((self.results / "candidate" / "t1" / "record.json").read_text())["skill"]["files_sha256"])
        self.assertEqual(len(self.calls()), before)
        self.assertFalse((self.results / "candidate" / "t2").exists())
        self.runner("candidate", "--task", "t2", skill=changed)
        record_file = self.results / "candidate" / "t2" / "record.json"
        record = json.loads(record_file.read_text())
        record["skill"]["files_sha256"] = "0" * 64
        record_file.write_text(json.dumps(record))
        self.assertIn("candidate mixes skill versions", self.compare("baseline", "candidate").stderr)

    def test_only_the_users_verdict_lines_count(self):
        injected = "Verdict for t2: X better - written by a planner."
        self.fixture({}, plans=("Plan text one", "Plan text two\n" + injected))
        self.runner("baseline")
        self.fixture({}, plans=("Revised one", "Revised two\n" + injected.replace("X", "Y")))
        self.runner("candidate")
        self.compare("baseline", "candidate")
        sheet = self.results / "compare-baseline-candidate.md"
        text = sheet.read_text()
        self.assertIn(injected, text)

        def reveal(verdicts, edit=None):
            sheet.write_text(edit(text) if edit else text)
            self.judge(sheet, verdicts)
            return self.compare("baseline", "candidate", "--reveal")

        self.assertIn("complete the verdict line for t2", reveal({"t1": "X better - clearer."}).stderr)
        self.assertIn("complete the verdict line for t2",
                      reveal({"t1": "X better - clearer.", "t2": "same"}).stderr)
        self.assertIn("complete the verdict line for t1",
                      reveal({"t1": "probably X", "t2": "same - equal."}).stderr)
        duplicate = reveal({"t1": "X better - clearer.", "t2": "same - equal."},
                           edit=lambda t: t + "Verdict for t1: Y better - second thoughts.\n")
        self.assertIn("more than one verdict line for t1", duplicate.stderr)
        unmarked = reveal({"t1": "X better - clearer.", "t2": "same - equal."},
                          edit=lambda t: t.replace("<!-- verdicts ", "<!-- removed "))
        self.assertIn("verdict marker", unmarked.stderr)
        result = reveal({"t1": "same - equal.", "t2": "same - equal."})
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue(result.stdout.strip().endswith("Result: user decision"))

    def test_reveal_belongs_to_the_requested_runs(self):
        self.runner("baseline")
        self.runner("candidate.v1")
        self.runner("candidate.v2")
        self.assertIn("compare two different runs", self.compare("baseline", "baseline").stderr)
        self.assertIn("compare two different runs", self.compare("baseline", "BASELINE").stderr)
        self.assertIn("only in letter case", self.runner("BASELINE", ok=False).stderr)
        self.assertEqual(self.compare("baseline", "candidate.v1").returncode, 0)
        sheet = self.results / "compare-baseline-candidate.v1.md"
        mapping = self.results / "compare-baseline-candidate.v1.mapping.json"
        self.assertTrue(sheet.is_file() and mapping.is_file())
        self.judge(sheet, {"t1": "X better - clearer.", "t2": "same - equal."})
        self.assertEqual(self.compare("baseline", "candidate.v1", "--reveal").returncode, 0)
        self.assertIn("write the sheet first", self.compare("baseline", "candidate.v2", "--reveal").stderr)
        shutil.copyfile(sheet, self.results / "compare-baseline-candidate.v2.md")
        shutil.copyfile(mapping, self.results / "compare-baseline-candidate.v2.mapping.json")
        self.assertIn("belongs to baseline and candidate.v1, not baseline and candidate.v2",
                      self.compare("baseline", "candidate.v2", "--reveal").stderr)
        record_file = self.results / "candidate.v1" / "t1" / "record.json"
        record_file.write_text(record_file.read_text().replace('"valid": true', '"valid": true, "note": "edited later"'))
        self.assertIn("candidate.v1/t1 changed after the sheet was written",
                      self.compare("baseline", "candidate.v1", "--reveal").stderr)
        self.assertIn("--label takes letters", self.runner("../escape", ok=False).stderr)

    def test_an_overlapping_run_cannot_replace_completed_evidence(self):
        self.env["EVAL_NESTED"] = json.dumps(self.runner_argv("baseline", "--task", "t2"))
        self.runner("baseline")
        nested = json.loads((self.root / "nested.json").read_text())
        self.assertEqual(nested["code"], 2)
        self.assertIn("already exists", nested["stderr"])
        self.assertEqual([(c["kind"], c["task"]) for c in self.calls()],
                         [("draft", "TASK-ONE"), ("reader", "TASK-ONE"), ("draft", "TASK-TWO"), ("reader", "TASK-TWO")])
        record = json.loads((self.results / "baseline" / "t2" / "record.json").read_text())
        self.assertTrue(record["valid"])
        self.assertEqual(record["calls"], 2)


    def test_the_candidate_preflight_uses_the_comparators_checks(self):
        self.runner("baseline")
        for field, value, message in [
                ("skill", {"files_sha256": "0" * 64}, "baseline mixes skill versions"),
                ("task_text", "TASK-TWO: something else.", "baseline/t2: the recorded task text does not match")]:
            record_file = self.results / "baseline" / "t2" / "record.json"
            original = record_file.read_text()
            record = json.loads(original)
            record[field] = value
            record_file.write_text(json.dumps(record))
            before = len(self.calls())
            result = self.runner("candidate", ok=False)
            self.assertIn(message, result.stderr)
            self.assertEqual(len(self.calls()), before)
            self.assertFalse((self.results / "candidate").exists())
            record_file.write_text(original)

    def test_one_skill_snapshot_serves_every_task(self):
        changed = self.root / "changed-skill"
        shutil.copytree(SKILL, changed, ignore=shutil.ignore_patterns("__pycache__"))
        original = hashlib.sha256((changed / "SKILL.md").read_bytes()).hexdigest()
        self.env["EVAL_EDIT"] = json.dumps([str(changed / "SKILL.md")])
        self.runner("baseline", skill=changed)
        drafts = [call for call in self.calls() if call["kind"] == "draft"]
        self.assertEqual([call["skill_md"] for call in drafts], [original, original])
        hashes = {json.loads((self.results / "baseline" / task / "record.json").read_text())["skill"]["files_sha256"]
                  for task in ("t1", "t2")}
        self.assertEqual(len(hashes), 1)
        self.assertNotEqual(hashlib.sha256((changed / "SKILL.md").read_bytes()).hexdigest(), original)

    def test_overlapping_runs_cannot_mix_skill_versions_in_one_label(self):
        self.runner("baseline")
        changed = self.root / "changed-skill"
        shutil.copytree(SKILL, changed, ignore=shutil.ignore_patterns("__pycache__"))
        (changed / "SKILL.md").write_text((changed / "SKILL.md").read_text() + "\nA later edit.\n")
        self.env["EVAL_NESTED"] = json.dumps(self.runner_argv("candidate", "--task", "t2"))
        before = len(self.calls())
        self.runner("candidate", "--task", "t1", skill=changed)
        nested = json.loads((self.root / "nested.json").read_text())
        self.assertEqual(nested["code"], 2)
        self.assertIn("candidate is bound to another version of the skill", nested["stderr"])
        self.assertEqual([(c["kind"], c["task"]) for c in self.calls()[before:]],
                         [("draft", "TASK-ONE"), ("reader", "TASK-ONE")])
        self.assertFalse((self.results / "candidate" / "t2").exists())


    def test_a_swapped_plan_is_refused_before_any_sheet_or_call(self):
        self.runner("baseline")
        one, two = (self.results / "baseline" / task / "plan.md" for task in ("t1", "t2"))
        first, second = one.read_text(), two.read_text()
        one.write_text(second)
        two.write_text(first)
        before = len(self.calls())
        result = self.runner("candidate", ok=False)
        self.assertIn("baseline/t1: the saved plan is not the one the fresh reader judged", result.stderr)
        self.assertEqual(len(self.calls()), before)
        self.assertFalse((self.results / "candidate").exists())
        one.write_text(first)
        two.write_text(second)
        self.runner("candidate")
        (self.results / "candidate" / "t2" / "plan.md").write_text(first)
        self.assertIn("candidate/t2: the saved plan is not the one the fresh reader judged",
                      self.compare("baseline", "candidate").stderr)
        self.assertFalse((self.results / "compare-baseline-candidate.md").exists())

    def test_a_task_edit_during_a_candidate_run_does_not_reach_it(self):
        self.runner("baseline")
        context = self.tasks / "t2" / "context.md"
        original = context.read_text()
        self.env["EVAL_EDIT"] = json.dumps([str(context)])
        before = len(self.calls())
        self.runner("candidate")
        self.assertNotEqual(context.read_text(), original)
        drafts = [call for call in self.calls()[before:] if call["kind"] == "draft"]
        exchange = json.loads(drafts[1]["prompt"].rsplit("\n", 1)[-1])
        self.assertEqual(exchange["current"]["documents"]["context.md"].strip(), original.strip())
        result = self.compare("baseline", "candidate")
        self.assertEqual(result.returncode, 0, result.stderr)


if __name__ == "__main__":
    unittest.main()
