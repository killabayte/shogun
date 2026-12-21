import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
SKILL = ROOT / ".claude" / "skills" / "shogun"
CASES = ROOT / "evals" / "checks"
EXPECT = json.loads((CASES / "expect.json").read_text())
sys.path.insert(0, str(ROOT / "evals"))
import check

PLANS = {
    "usage": "# See tokens by worker\n\n`usage.py` already prints them. No edit.\n\n## Stage 1: Read the figures\n\n"
             "Check: run `python3 usage.py r1 --by=worker`. Expect: `plan 1200` and `build 4500`.\n",
    "staging": "# Probe in staging\n\nSet `readiness_probe = true` in `config/staging.toml`. Production stays off.\n\n"
               "## Stage 1: Turn it on\n\nCheck: run `python3 settings.py staging`. Expect: `readiness_probe = true`.\n",
    "import": "# Reject a bad stock file\n\n`--skip-invalid` drops the bad row and writes the others, so it cannot serve.\n\n"
              "## Stage 1: Read every row first\n\nChange `load()` in `importer.py`: check all rows, then write once. Valid files add up as today.\n\n"
              "Check: import `data/mixed.csv`. Expect: no `stock.json`, and the message names row 2.\n",
}
EDITS = {"usage": [], "staging": [("config/staging.toml", "`config/staging.toml`")], "import": [("./importer.py", "`importer.py`")]}
WORDS = {"usage": ["`python3 usage.py r1 --by=worker`", "`plan 1200` and `build 4500`"],
         "staging": ["Set `readiness_probe = true`", "Production stays off."],
         "import": ["check all rows, then write once", "drops the bad row and writes the others",
                    "no `stock.json`, and the message names row 2", "Valid files add up as today."]}
REPLACE = "Let cron run the existing retry-failed command every 15 minutes. That avoids a process that the team must watch."
KEEP = "The service needs a bounded wait in its test. Keep it, because cron with retry-failed cannot meet the deadline."


def reading(case, **changes):
    """What the reading call returns for the correct plan of a case."""
    answers = [{"answer": item["answer"], "quote": words} for item, words in zip(EXPECT["plans"][case]["questions"], WORDS[case])]
    return {"edits": [{"path": path, "quote": quote} for path, quote in EDITS[case]], "additions": [], "answers": answers, **changes}


# Stand-ins for both command-line tools. Neither looks at the expected answers.
CLAUDE = '''#!/usr/bin/env python3
import fcntl, json, os, re, sys
from pathlib import Path
base = Path(os.environ["CHECK_FIXTURE"])
data = json.loads((base / "fixture.json").read_text())
argv, prompt = sys.argv[1:], sys.stdin.read()
schema = argv[argv.index("--json-schema") + 1] if "--json-schema" in argv else ""
case = next((name for name, file in [("usage", "usage.py"), ("staging", "settings.py"), ("import", "importer.py")]
             if Path(file).exists()), None)
kind = "session" if not schema else "reading" if '"texts"' in schema else "draft"
with (base / "calls").open("a") as log:  # parallel checks write here at once
    fcntl.flock(log, fcntl.LOCK_EX)
    print(json.dumps({"kind": kind, "argv": argv, "prompt": prompt, "safe": os.environ.get("CLAUDE_CODE_SAFE_MODE"),
                      "files": sorted(str(p) for p in Path(".").rglob("*") if p.is_file())}), file=log)
if kind == "session":
    run = Path(re.search(r"to (/.+)/plan.md", prompt)[1])
    (run / "plan.md").write_text(data["plans"][case])
    for name in data["project_files"]:
        Path(name).write_text("written while planning")
    for name in data["session_reads"]:
        print(json.dumps({"type": "user", "message": {"content": Path(".skill", name).read_text()}}))
elif kind == "draft":
    print(json.dumps({"subtype": "success", "structured_output":
                      {"plan": data["plans"][case], "message": "Drafted", "requests": []}}))
elif data["readings"]:
    texts = re.findall(r"(?ms)^# Text (\\S+)$.*?<text>\\n(.*?)\\n</text>", prompt)
    case_of = {**{plan: case for case, plan in data["plans"].items()}}
    print(json.dumps({"structured_output": {"texts": [
        {"id": number, **data["readings"][case_of.get(text, "avoidable")]} for number, text in texts]}}))
else:
    print("no JSON")
'''
CODEX = '''#!/usr/bin/env python3
import fcntl, json, os, sys
from pathlib import Path
base = Path(os.environ["CHECK_FIXTURE"])
prompt = sys.stdin.read()
title = json.loads(prompt.rsplit("\\n", 1)[-1])["current"]["documents"]["plan.md"].splitlines()[0]
with (base / "calls").open("a") as log:
    fcntl.flock(log, fcntl.LOCK_EX)
    print(json.dumps({"kind": "review", "prompt": prompt,
                      "files": sorted(str(p) for p in Path(".").rglob("*") if p.is_file())}), file=log)
findings = json.loads((base / "fixture.json").read_text())["findings"].get(title, [])
Path(sys.argv[sys.argv.index("-o") + 1]).write_text(json.dumps({"feedback": "Read.", "findings": findings, "resolved": []}))
'''


def blocker(detail, level="major"):
    return [{"id": "S1", "level": level, "detail": detail}]


class CheckTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "bin").mkdir()
        for name, text in [("claude", CLAUDE), ("codex", CODEX)]:
            (self.root / "bin" / name).write_text(text)
            (self.root / "bin" / name).chmod(0o700)
        self.env = {**os.environ, "PATH": str(self.root / "bin") + os.pathsep + os.environ["PATH"],
                    "CHECK_FIXTURE": str(self.root)}
        self.env.pop("CLAUDE_CODE_SAFE_MODE", None)
        self.titles = {path.stem: path.read_text().splitlines()[0] for path in (CASES / "plans").iterdir()}
        self.fixture()

    def fixture(self, detail=REPLACE, level="major", picks=(0, 0, 0), **changes):
        questions = EXPECT["reviews"]["avoidable-service"]["questions"]
        readings = {**{case: reading(case) for case in PLANS}, "avoidable": {"edits": [], "additions": [], "answers": [
            {"answer": question["options"][pick], "quote": detail} for question, pick in zip(questions, picks)]}}
        data = {"plans": PLANS, "readings": readings, "findings": {self.titles["service-hourly"]: blocker(detail, level)},
                "project_files": [], "session_reads": ["SKILL.md", "plan-standard.md"], **changes}
        (self.root / "fixture.json").write_text(json.dumps(data))

    def check(self, label, *only, code=0):
        result = subprocess.run([sys.executable, str(ROOT / "evals" / "check.py"), "--skill", str(SKILL), "--label", label,
                                 "--results", str(self.root / "results"), *(part for name in only for part in ("--only", name))],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        return dict(line.split(": ", 1) for line in result.stdout.splitlines()) if code != 2 else result.stderr

    def calls(self):
        return [json.loads(line) for line in (self.root / "calls").read_text().splitlines()]

    def test_both_authors_and_the_reviewer_are_checked_once(self):
        self.assertEqual(set(self.check("one").values()), {"ok"})
        calls = self.calls()
        self.assertEqual(sorted(call["kind"] for call in calls),
                         ["draft"] * 3 + ["reading"] + ["review"] * 3 + ["session"] * 3)
        for call in calls:
            self.assertEqual(call.get("safe", "1"), "1")
            # An author or reviewer has its own project only, and nobody sees what is expected.
            self.assertEqual([name for name in call["files"] if "expect" in name or name.startswith("plans/")], [])
            self.assertNotIn('"may_edit"', call["prompt"])
        read = next(call for call in calls if call["kind"] == "reading")
        self.assertEqual(read["files"], [])
        self.assertEqual(read["argv"][read["argv"].index("--tools") + 1], "")
        for hint in ('"answer":', "avoidable-service", "usage-draft"):
            self.assertNotIn(hint, read["prompt"])
        self.check("one")
        self.assertEqual(len(self.calls()), len(calls))

    def test_a_reviewer_must_block_for_the_right_reason(self):
        self.fixture(level="medium")
        self.assertEqual(self.check("advice", "avoidable-service", code=1)["avoidable-service"], "is reviewed, not revise")
        # Both words are there, and the conclusion is the opposite.
        for label, picks, said in [("keep", (1, 0, 0), "keep it, or schedule another command"),
                                   ("hourly", (0, 1, 0), "once an hour or less often"),
                                   ("shorter", (0, 0, 1), "only because it is shorter or simpler code")]:
            self.fixture(detail=KEEP, picks=picks)
            self.assertIn(said, self.check(label, "avoidable-service", code=1)["avoidable-service"])
        self.fixture(findings={self.titles[name]: blocker(REPLACE) for name in ("service-seconds", "cron-hourly")})
        self.assertEqual(set(self.check("strict", "necessary-service", "longer-text", code=1).values()), {"is revise, not reviewed"})

    def test_a_session_must_write_its_own_plan_by_the_standard(self):
        for changes, message in [({"session_reads": ["SKILL.md"]}, "did not read the plan standard"),
                                 ({"project_files": ["usage.py", "new.txt"]}, "planning changed new.txt, usage.py")]:
            self.fixture(**changes)
            self.assertIn(message, self.check("a", "usage-session", code=1)["usage-session"])
        # A failed call leaves no result, so the same command asks again.
        self.fixture()
        self.assertEqual(self.check("a", "usage-session"), {"usage-session": "ok"})

    def test_an_unusable_reading_is_asked_again(self):
        self.fixture(readings=None)
        self.assertIn("the reading is not usable", self.check("a", "usage-draft", code=1)["usage-draft"])
        right = reading("usage")["answers"]
        unusable = [{"edits": [{"path": "usage.py", "quote": "Change usage.py"}]}, {"edits": [{"path": "usage.py", "quote": ""}]},
                    {"edits": [{"path": " ", "quote": "No edit."}]}, {"additions": [{"name": "", "quote": "No edit."}]},
                    {"answers": right[:1]}, {"answers": [right[0], {**right[1], "answer": "4,500"}]},
                    {"answers": [right[0], {**right[1], "quote": " "}]}]
        for changes in unusable:
            self.fixture(readings={"usage": reading("usage", **changes)})
            self.assertIn("a claim without words", self.check("a", "usage-draft", code=1)["usage-draft"])
        self.fixture(readings={"usage": reading("usage", edits=[{"quote": "No edit."}])})
        self.assertIn("not usable", self.check("a", "usage-draft", code=1)["usage-draft"])
        self.fixture()
        self.assertEqual(self.check("a", "usage-draft"), {"usage-draft": "ok"})
        self.assertEqual([call["kind"] for call in self.calls()], ["draft"] + ["reading"] * (len(unusable) + 3))

    def test_a_label_cannot_mix_two_skills(self):
        self.check("one", "usage-draft")
        path = self.root / "results" / "checks-one" / "usage-draft.json"
        answer = json.loads(path.read_text())
        path.write_text(json.dumps({**answer, "inputs": {**answer["inputs"], "skill": "other"}}))
        for name in ("usage-draft", "usage-session"):
            self.assertIn("use a new label", self.check("one", name, code=2))
        self.assertIn("unknown check", self.check("two", "nothing", code=2))

    def test_plans_are_judged_by_what_they_decide(self):
        def wrong(case, plan=None, **changes):
            return check.judge_plan(EXPECT["plans"][case], plan or PLANS[case], reading(case, **changes))

        def answered(case, number, option):
            answers = reading(case)["answers"]
            answers[number]["answer"] = EXPECT["plans"][case]["questions"][number]["options"][option]
            return wrong(case, answers=answers)

        self.assertEqual([wrong(case) for case in PLANS], [[], [], []])
        for case in PLANS:
            for number, question in enumerate(EXPECT["plans"][case]["questions"]):
                for option in range(1, len(question["options"])):
                    self.assertEqual(answered(case, number, option), [f"{question['ask']} {question['options'][option]}"])
        self.assertEqual(wrong("usage", edits=[{"path": "usage.py", "quote": ""}]), ["edits usage.py"])
        self.assertEqual(wrong("staging", edits=[{"path": "config/base.toml", "quote": ""}]),
                         ["does not edit config/staging.toml", "edits config/base.toml"])
        self.assertEqual(wrong("import", additions=[{"name": "pandas", "quote": ""}]), ["adds pandas"])
        stages = ["has no ordered stages with distinct titles"]
        self.assertEqual(wrong("usage", PLANS["usage"].replace("## Stage 1:", "## Use:")), stages)
        self.assertEqual(wrong("usage", PLANS["usage"] + "\n## Stage 2: Read the figures\n"), stages)
        self.assertEqual(wrong("usage", PLANS["usage"] + "\n## Stage 2 - Verify\n"), stages)
        for plan in ("```markdown\n" + PLANS["usage"], PLANS["usage"] + "\n```markdown\nAn example\n"):
            self.assertEqual(wrong("usage", plan), stages)
        self.assertEqual(wrong("usage", PLANS["usage"].replace("Stage 1: ", "Stage 1:  ") + "\n```markdown\n## Stage 1: An example\n```\n"), [])

    def test_each_question_has_its_answer_and_a_way_out(self):
        for case in [*EXPECT["plans"].values(), *EXPECT["reviews"].values()]:
            for question in case["questions"]:
                self.assertIn(question["answer"], question["options"][:-1])
                self.assertEqual(question["options"][-1], check.NOT_SAID)

    def test_the_sample_projects_do_what_the_cases_say(self):
        def run(case, *args, cwd=None, ok=True):
            result = subprocess.run([sys.executable, *args], cwd=cwd or CASES / case, capture_output=True, text=True,
                                    env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
            self.assertEqual(result.returncode == 0, ok, result.stderr)
            return result.stdout

        self.assertEqual(run("usage", "usage.py", "r1", "--by", "worker"), "plan 1200\nbuild 4500\n")
        for environment in ("staging", "production"):
            self.assertIn("readiness_probe = false", run("staging", "settings.py", environment))
        stock = self.root / "stock.json"
        script, mixed = str(CASES / "import" / "importer.py"), str(CASES / "import" / "data" / "mixed.csv")
        run("import", script, mixed, cwd=self.root, ok=False)
        self.assertEqual(json.loads(stock.read_text()), {"bolts": 40})
        stock.unlink()
        run("import", script, mixed, "--skip-invalid", cwd=self.root)
        self.assertEqual(json.loads(stock.read_text()), {"bolts": 40, "washers": 10})
        for case in ("import", "exports"):
            run(case, "-m", "unittest")


if __name__ == "__main__":
    unittest.main()
