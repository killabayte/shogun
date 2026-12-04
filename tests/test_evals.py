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
import json, os, sys
from pathlib import Path
base = Path(os.environ["EVAL_FIXTURE"])
prompt = sys.stdin.read()
argv = sys.argv[1:]
kind = "reader" if "questions" in argv[argv.index("--json-schema") + 1] else "draft"
task = next(name for name in ("TASK-ONE", "TASK-TWO") if name in prompt)
files = sorted(str(path.relative_to(".")) for path in Path(".").rglob("*")
               if path.is_file() and ".shogun" not in path.parts)
with (base / "calls").open("a") as log:
    print(json.dumps({"kind": kind, "task": task, "argv": argv, "prompt": prompt, "files": files}), file=log)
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

    def runner(self, label, *extra, ok=True):
        result = subprocess.run([sys.executable, str(RUNNER), "--skill", str(SKILL), "--label", label,
                                 "--tasks", str(self.tasks), "--results", str(self.results), *extra],
                                env=self.env, capture_output=True, text=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr + result.stdout)
        return result

    def compare(self, *args):
        return subprocess.run([sys.executable, str(COMPARE), *args, "--results", str(self.results)],
                              env=self.env, capture_output=True, text=True)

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
        self.assertIn("record a valid 'baseline' run first", result.stderr)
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
        self.assertIn("compare-baseline-candidate.md already exists", self.compare("baseline", "candidate").stderr)
        self.assertIn("complete the verdict line", self.compare("baseline", "candidate", "--reveal").stderr)

        def letter(task, label):
            return "X" if mapping["tasks"][task]["X"] == label else "Y"

        def judge(t1, t2):
            verdicts = {"t1": t1, "t2": t2}
            lines = []
            for line in text.splitlines():
                for task, verdict in verdicts.items():
                    if line.startswith(f"Verdict for {task}:"):
                        line = f"Verdict for {task}: {verdict} - one sentence."
                lines.append(line)
            sheet.write_text("\n".join(lines))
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


if __name__ == "__main__":
    unittest.main()
