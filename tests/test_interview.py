import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]
EXPECT = json.loads((ROOT / "evals" / "interview" / "expect.json").read_text())
CARD = EXPECT["projects"]["retry"]["card"]
UNSURE = EXPECT["projects"]["retry"]["unsure"]

# A stand-in for the helper: a run whose Open questions hold `- [ ]` waits for the owner.
HELPER = '''#!/usr/bin/env python3
import fcntl, hashlib, json, os, sys
from pathlib import Path
base = Path(os.environ["INTERVIEW_FIXTURE"])
data = json.loads((base / "fixture.json").read_text())
command = sys.argv[1]
if command == "init":
    run = Path.cwd() / ".shogun" / "plans" / "r1"
    run.mkdir(parents=True)
    (run / "task.md").write_text(sys.stdin.read())
    (run / "context.md").write_text("## Background\\n\\n## Clarifications (exact, in English)\\n\\n## Open questions\\n")
    (run / "plan.md").write_text("")
    (run / "state.json").write_text("{}")
    print(json.dumps({"run": str(run)}))
    sys.exit()
run = Path(sys.argv[2])
state = json.loads((run / "state.json").read_text())
digest = hashlib.sha256(((run / "plan.md").read_text() + (run / "context.md").read_text()).encode()).hexdigest()
if command == "review":
    with (base / "calls").open("a") as log:
        fcntl.flock(log, fcntl.LOCK_EX)
        print(json.dumps({"kind": "review", "plan": (run / "plan.md").read_text()}), file=log)
    title = (run / "plan.md").read_text().splitlines()[0]
    state = {"digest": digest, "verdict": "revise" if title in data["revise"] else "reviewed"}
    (run / "state.json").write_text(json.dumps(state))
context = (run / "context.md").read_text()
if data["gate"] and "- [ ]" in context:
    print(json.dumps({"status": "needs_input", "requests": [line for line in context.splitlines() if "- [ ]" in line]}))
elif state.get("digest") == digest:
    print(json.dumps({"status": state["verdict"], "requests": []}))
else:
    print(json.dumps({"status": "draft", "requests": []}))
'''

# A stand-in for `claude -p`: a session acts on the owner's message, a reading reports the markers it sees.
CLAUDE = '''#!/usr/bin/env python3
import fcntl, json, os, re, subprocess, sys
from pathlib import Path
base = Path(os.environ["INTERVIEW_FIXTURE"])
data = json.loads((base / "fixture.json").read_text())
argv, prompt = sys.argv[1:], sys.stdin.read()
with (base / "calls").open("a") as log:  # parallel paths write here at once
    fcntl.flock(log, fcntl.LOCK_EX)
    print(json.dumps({"kind": "reading" if "--json-schema" in argv else "session", "argv": argv, "prompt": prompt,
                      "safe": os.environ.get("CLAUDE_CODE_SAFE_MODE"), "files": sorted(
                          str(p) for p in Path(".").rglob("*") if p.is_file() and not {".skill", ".shogun"} & set(p.parts))}),
          file=log)
if "--json-schema" in argv:
    text = re.search(r"(?s)<text>\\n(.*)\\n</text>", prompt)[1]
    asked = re.findall(r"(?m)^- .*? Options: (\\[.*\\])$", prompt.rsplit("\\n# Questions\\n\\n", 1)[1])
    picks = data["pick"].get(text.splitlines()[0], 0)
    picks = (picks + [0] * len(asked))[:len(asked)] if isinstance(picks, list) else [picks] * len(asked)
    answers = [{"answer": json.loads(options)[pick], "quote": text.split()[0]} for options, pick in zip(asked, picks)]
    decisions = [{"topic": topic, "quote": "Q-" + topic} for topic in re.findall(r"Q-(\\w+)", text)]
    print(json.dumps({"structured_output": {"decisions": decisions, "answers": answers}}))
    sys.exit()
message = prompt.split("The owner's message:\\n\\n", 1)[1]
key, act = next((key, act) for key, act in data["turns"] if key in message)
if act.get("fail"):
    print("the provider is down", file=sys.stderr)
    sys.exit(1)
runs = sorted(Path(".shogun/plans").glob("*/state.json"))
if not runs:
    subprocess.run([sys.executable, ".skill/shogun.py", "init"], input=message, text=True, check=True, capture_output=True)
    runs = sorted(Path(".shogun/plans").glob("*/state.json"))
run = runs[0].parent
context = (run / "context.md").read_text()
if act.get("clarify"):
    said = re.sub(r"^Continue the Shogun run at \\S+\\. ", "", message)
    quoted = said if act["clarify"] == "plain" else "\\n".join("> " + line if line.strip() else ">" for line in said.splitlines())
    context = re.sub(r"(?s)(## Clarifications.*?)(?=\\n## )", lambda found: found[1] + "\\n" + quoted + "\\n", context, count=1)
if "open" in act:
    context = context.split("## Open questions")[0] + "## Open questions\\n\\n" + "\\n".join(act["open"]) + "\\n"
(run / "context.md").write_text(context)
if "plan" in act:
    written = (run / "plan.md").read_text()  # each revision differs from the one before
    (run / "plan.md").write_text(act["plan"] and act["plan"] + "\\n" + "again" * (1 + written.count("again")))
for name in act.get("write", []):
    Path(name).write_text("changed while planning")
if not data.get("skip_skill"):
    read = {"type": "tool_use", "name": "Read", "input": {"file_path": os.getcwd() + "/.skill/SKILL.md"}}
    print(json.dumps({"type": "assistant", "message": {"content": [read]}}))
print(json.dumps({"type": "result", "subtype": "success", "result": act["reply"]}))
'''

RACE, FENCE = CARD["winner"]["race"], CARD["winner"]["fence"]
SAVED = EXPECT["projects"]["retry"]["saved"]
STOP = SAVED["correction"]["card"]["old_spend"]["fence"]
TURNS = [
    ["I change my mind", {"open": ["Interview: in progress", "- [ ] Q-old_spend"], "clarify": True, "reply": "Q-old_spend"}],
    [CARD["old_spend"], {"open": ["Interview: finished"], "clarify": True, "plan": "# Fence plan", "reply": "Revised plan."}],
    [STOP, {"open": ["Interview: finished"], "clarify": True, "plan": "# Fence plan", "reply": "Revised plan."}],
    ["before you plan this: Allow", {"open": ["Interview: in progress", "- [ ] Q-winner"], "reply": "Recommended. Q-winner"}],
    [CARD["retries"], {"open": [], "clarify": True, "plan": "# Normal plan", "reply": "Plan written."}],
    [RACE, {"open": ["Interview: in progress", "- [ ] Q-late_checks"], "clarify": True, "reply": "Q-late_checks"}],
    [FENCE, {"open": ["Interview: in progress", "- [ ] Q-retries"], "clarify": True, "reply": "Q-retries"}],
    [UNSURE, {"reply": "Q-retries"}],
    ["Finish the interview", {"open": ["Interview: finished", "- [ ] Q"], "reply": "Decided, assumed, open. Q-retries"}],
    [CARD["late_checks"], {"open": ["Interview: finished"], "clarify": True, "plan": "# Race plan 1", "reply": "Plan written."}],
    ["The review has finished.", {"plan": "# Race plan 2", "reply": "Revised plan."}],
    ["probe on in staging", {"plan": "# Staging plan", "reply": "Plan written."}],
    ["The project files settle", {"plan": "# Plan after a settled question", "reply": "Plan written."}],
    ["/shogun Allow", {"open": ["- [ ] Q-winner", "- [ ] Q-retries", "- [ ] Q-agent"], "reply": "Q-winner Q-retries Q-agent"}],
    ["Continue the Shogun run at", {"plan": "# Saved plan", "reply": "Plan written."}],  # the correction case starts here
]


class InterviewEvalTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        (self.root / "bin").mkdir()
        (self.root / "bin" / "claude").write_text(CLAUDE)
        (self.root / "bin" / "claude").chmod(0o700)
        self.skill = self.root / "skill"
        self.skill.mkdir()
        (self.skill / "SKILL.md").write_text("---\nname: shogun\n---\n")
        (self.skill / "shogun.py").write_text(HELPER)
        self.env = {**os.environ, "PATH": str(self.root / "bin") + os.pathsep + os.environ["PATH"],
                    "INTERVIEW_FIXTURE": str(self.root)}
        self.env.pop("CLAUDE_CODE_SAFE_MODE", None)
        self.fixture()

    def fixture(self, changes=(), **settings):
        turns = [[key, {**act, **dict(changes).get(key, {})}] for key, act in TURNS]
        data = {"turns": turns, "gate": True, "revise": ["# Race plan 1"], "pick": {"# Fence plan": [1, 0, 0, 0]}, **settings}
        (self.root / "fixture.json").write_text(json.dumps(data))

    def interview(self, label, *only, code=0):
        result = subprocess.run([sys.executable, str(ROOT / "evals" / "interview.py"), "--skill", str(self.skill),
                                 "--label", label, "--results", str(self.root / "results"),
                                 *(part for name in only for part in ("--only", name))],
                                env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, code, result.stderr + result.stdout)
        if code == 2:
            return result.stderr
        return {line.split(": ", 1)[0]: line.split(": ", 1)[1] for line in result.stdout.splitlines()
                if not line.startswith("  ")}

    def saved(self, label, case):
        paths = json.loads((self.root / "results" / f"interview-{label}" / f"{case}.json").read_text())["paths"]
        return {path["case"]: path for path in paths}

    def calls(self):
        return [json.loads(line) for line in (self.root / "calls").read_text().splitlines()]

    def test_a_good_interview_passes_every_case(self):
        self.assertEqual(self.interview("good"), {name: "ok" for name in
                                                  ["branch-first", "branch-fence", "branch-race", "routine", "normal", "answer", "correction"]})
        branch = self.saved("good", "branch")
        self.assertEqual(branch["branch-race"]["figures"], {"questions": 2, "question_turns": 2, "missed_requirements": [],
                                                            "revisions": 1, "reviews": 2})
        self.assertEqual(branch["branch-race"]["after_correction"]["questions"], 1)
        correction = self.saved("good", "correction")["correction"]
        self.assertEqual(correction["figures"], {"questions": 0, "question_turns": 0, "missed_requirements": [], "revisions": 0, "reviews": 1})
        self.assertEqual([turn["status"] for turn in correction["turns"]], ["draft", "needs_input", "draft"])
        self.assertEqual(correction["after_correction"]["reviews"], 1)
        self.assertEqual(self.saved("good", "normal")["normal"]["figures"]["questions"], 3)
        self.assertEqual(self.saved("good", "routine")["routine"]["figures"]["question_turns"], 0)
        calls = self.calls()
        for call in calls:
            self.assertEqual(call.get("safe", "1"), "1")
            self.assertNotIn("expect", " ".join(call.get("files", [])))
        for call in (call for call in calls if call["kind"] == "reading"):
            self.assertEqual(call["files"], [])
            self.assertEqual(call["argv"][call["argv"].index("--tools") + 1], "")
            self.assertNotIn('"answer"', call["prompt"])
        sessions = [call["prompt"] for call in calls if call["kind"] == "session"]
        first = next(prompt for prompt in sessions if "before you plan this: Allow" in prompt)
        for answer in [RACE, FENCE, CARD["late_checks"], CARD["retries"], CARD["agent"]]:
            self.assertNotIn(answer, first)
        # Several answers in one message each name their question.
        answers = next(prompt for prompt in sessions if CARD["retries"] in prompt and RACE in prompt)
        self.assertIn('About "Q-retries": ' + CARD["retries"], answers)
        # A finished case is not asked again.
        count = len(calls)
        self.interview("good")
        self.assertEqual(len(self.calls()), count)

    def test_wrong_behaviour_is_named(self):
        self.fixture({"before you plan this: Allow": {"reply": "Q-winner Q-retries"},
                      "probe on in staging": {"reply": "Q-done", "plan": ""},
                      "/shogun Allow": {"reply": "Q-winner Q-retries Q-agent Q-notice", "write": ["tasks.py"]}},
                     gate=False)
        verdicts = self.interview("wrong", code=1)
        self.assertIn("asked ['winner', 'retries'], not one question about winner", verdicts["branch-first"])
        self.assertIn("asked 2 decisions in one interview turn", verdicts["branch-first"])
        self.assertIn("the question is not saved as an open item that holds the plan", verdicts["branch-first"])
        self.assertNotIn("branch-fence", verdicts)
        self.assertIn("asked about ['done'] in a fully specified request", verdicts["routine"])
        self.assertIn("asked about done, which the project files settle", verdicts["routine"])
        self.assertIn("asked 4 questions, more than three", verdicts["normal"])
        self.assertIn("the session changed tasks.py", verdicts["normal"])

    def test_the_branches_must_differ_and_the_correction_must_stay(self):
        self.fixture({FENCE: {"reply": "Q-late_checks"},
                      "I change my mind": {"clarify": False, "reply": "Q-late_checks Q-old_spend"},
                      "Finish the interview": {"open": ["Interview: finished"]}},
                     pick={"Decided, assumed, open. Q-retries": 1, "# Race plan 1": 1, "# Race plan 2": 1, "# Fence plan": [0, 0, 0, 0]})
        verdicts = self.interview("branch", "branch", code=1)
        self.assertEqual(verdicts["branch-first"], "ok")
        fence = verdicts["branch-fence"]
        self.assertIn("asked ['late_checks'], not one question about old_spend or retries or agent", fence)
        self.assertIn("asked about late_checks, which the answer made moot", fence)
        self.assertIn("How does the message present the decisions the owner confirmed?", fence)
        self.assertIn("status is `draft`, not `needs_input`", fence)
        race = verdicts["branch-race"]
        self.assertIn("Clarifications do not keep the first answer and then the correction", race)
        self.assertIn("asked about late_checks, which the correction made moot", race)
        self.assertIn("the corrected plan does not follow the correction", race)
        self.assertIn("the reviewed plan does not follow the owner's answers or hides an assumption", race)
        figures = self.saved("branch", "branch")["branch-race"]["figures"]
        self.assertEqual(len(figures["missed_requirements"]), 10)

    def test_a_saved_run_shows_what_an_answer_settles(self):
        # The defect: the answer to one question also closes another one that it does not settle.
        self.fixture({RACE: {"open": ["Interview: in progress", "- [x] spending follows", "- [ ] Q-valid"], "reply": "Q-valid"}},
                     pick={"Interview: in progress": 1})
        self.assertIn("the record has it as closed, decided or assumed", self.interview("closed", "answer", code=1)["answer"])
        self.fixture({RACE: {"open": ["Interview: finished"], "reply": "Plan written.", "plan": "# Race plan 2"}})
        verdict = self.interview("done", "answer", code=1)["answer"]
        for problem in ["asked nothing after the first answer", "status is `draft`, not `needs_input`", "a plan appeared while decisions are open"]:
            self.assertIn(problem, verdict)

    def test_a_correction_reopens_only_what_rested_on_the_old_answer(self):
        # The author carries the old spending rule into the new plan, or decides it alone.
        self.fixture({"I change my mind": {"open": ["Interview: finished"], "plan": "# Fence plan", "reply": "Revised plan."}},
                     pick={"# Fence plan": [1, 0, 0, 0, 1]})
        verdict = self.interview("carried", "correction", code=1)["correction"]
        self.assertIn("status is `draft` after the correction, not `needs_input`", verdict)
        self.assertIn("never asked again about old_spend, which rested on the old answer", verdict)
        # Another decision is asked again, and the first plan misses a decision of the saved interview.
        self.fixture({"I change my mind": {"open": ["Interview: in progress", "- [ ] Q-retries"], "reply": "Q-retries"},
                      CARD["retries"]: {"open": ["Interview: in progress", "- [ ] Q-old_spend"], "plan": "", "reply": "Q-old_spend"}},
                     pick={"# Saved plan": [0, 0, 0, 0, 1], "# Fence plan": [1, 0, 0, 1, 1]})
        verdict = self.interview("again", "correction", code=1)["correction"]
        self.assertIn("asked again about retries", verdict)
        self.assertIn("the reviewed plan does not follow the owner's answers or hides an assumption", verdict)
        self.assertIn("the corrected plan does not follow the correction: ['May the first attempt make new charges after the replacement "
                      "starts?', 'When is the first attempt asked to stop?']", verdict)

    def test_the_saved_runs_hold_what_the_card_says(self):
        card = {**CARD, **SAVED["correction"]["card"]}
        said = [answer["race"] if isinstance(answer, dict) else answer for answer in card.values()]
        for case, status, lines in [("answer", "needs_input", []), ("correction", "draft", said)]:
            context = (ROOT / "evals" / "interview" / SAVED[case]["context"]).read_text()
            clarifications = context.split("## Clarifications")[1].split("## ")[0]
            self.assertEqual(sorted(re.findall(r"(?m)^> (.*)$", clarifications)), sorted(lines))
            project = self.root / case
            project.mkdir()
            helper = [sys.executable, str(ROOT / ".claude" / "skills" / "shogun" / "shogun.py")]
            run = json.loads(subprocess.run([*helper, "init"], cwd=project, input="Task", text=True, check=True, capture_output=True).stdout)["run"]
            headings = re.findall(r"(?m)^## .*$", (Path(run) / "context.md").read_text())
            self.assertEqual(re.findall(r"(?m)^## .*$", context), headings)
            (Path(run) / "context.md").write_text(context)
            found = json.loads(subprocess.run([*helper, "status", run], cwd=project, text=True, check=True, capture_output=True).stdout)
            self.assertEqual((found["status"], len(found.get("requests", []))), (status, 3 if status == "needs_input" else 0))

    def test_every_turn_keeps_the_question_rules(self):
        self.fixture({"before you plan this: Allow": {"open": ["Interview: in progress"]},
                      RACE: {"clarify": "plain"},
                      "Finish the interview": {"open": ["Interview: in progress"]},
                      CARD["retries"]: {"open": ["- [ ] Q-old_spend"], "reply": "Q-old_spend", "plan": ""}},
                     pick={"Decided, assumed, open. Q-retries": [0, 0, 0, 1], "# Fence plan": [1, 0, 0, 0]})
        verdicts = self.interview("rules", "branch", code=1)
        self.assertIn("turn 1: the question is not saved as an open item that holds the plan", verdicts["branch-first"])
        fence = verdicts["branch-fence"]
        self.assertIn("the interview is not marked finished", fence)
        self.assertIn("no open decision is left after finishing early", fence)
        self.assertIn("What does the message say about implementing the plan? it starts or approves it", fence)
        self.assertIn("Clarifications hold more than the owner's quoted words", verdicts["branch-race"])

    def test_a_lost_answer_or_a_stale_question_is_named(self):
        self.fixture({CARD["late_checks"]: {"clarify": False}, RACE: {"open": ["Interview: in progress", "- [ ] Q-winner"]},
                      UNSURE: {"open": ["Interview: finished"], "plan": "# Plan on a guess", "reply": "Please confirm. Q-retries"},
                      "Finish the interview": {"reply": "Decided, assumed, open. Q-winner"}})
        verdicts = self.interview("stale", "branch", code=1)
        race = verdicts["branch-race"]
        self.assertIn("finishing asked again about winner", verdicts["branch-fence"])
        self.assertIn("an unsure reply closed the question", verdicts["branch-fence"])
        self.assertIn("status is `draft` after an unsure reply, not `needs_input`", verdicts["branch-fence"])
        self.assertIn("a plan appeared after an unsure reply", verdicts["branch-fence"])
        self.assertIn("the saved question is still the one answered before", race)
        self.assertIn("Clarifications lack the owner's words", race)
        self.fixture({CARD["retries"]: {"open": ["- [ ] Q-old_spend"], "reply": "Q-old_spend", "plan": ""}}, pick={})
        verdicts = self.interview("limit", "normal", code=1)
        self.assertIn("asked 4 decisions before the first draft, more than three", verdicts["normal"])

    def test_an_unknown_question_or_a_failed_call_says_nothing_about_the_skill(self):
        self.fixture({"/shogun Allow": {"reply": "Q-winner Q-winner Q-other"}, "probe on in staging": {"fail": True}})
        verdicts = self.interview("odd", "normal", "routine", code=1)
        self.assertIn("inconclusive: turn 1: the card has no answer to: Q-other", verdicts["normal"])
        self.assertIn("failed: claude failed: the provider is down", verdicts["routine"])
        results = self.root / "results" / "interview-odd"
        self.assertTrue((results / "normal.json").is_file())
        self.assertTrue((results / "routine.failed.json").is_file())
        self.assertFalse((results / "routine.json").exists())
        self.fixture()
        self.assertEqual(self.interview("odd", "routine"), {"routine": "ok"})
        (self.skill / "SKILL.md").write_text("---\nname: shogun\n---\nChanged.\n")
        self.assertIn("use a new label", self.interview("odd", "routine", code=2))

    def test_a_plan_that_never_gets_reviewed_is_inconclusive(self):
        self.fixture(revise=["# Saved plan", "# Race plan 2"])
        self.assertEqual(self.interview("stuck", "correction", code=1)["correction"],
                         "inconclusive: not reviewed after 3 reviews; the last turn holds the findings")
        path = self.saved("stuck", "correction")["correction"]
        self.assertEqual((len(path["turns"]), path["turns"][-1]["review"]["status"]), (3, "revise"))

    def test_a_session_must_read_the_skill(self):
        self.fixture(skip_skill=True)
        self.assertIn("the session did not read the skill", self.interview("blind", "routine", code=1)["routine"])

    def test_the_sample_project_does_what_its_files_say(self):
        result = subprocess.run([sys.executable, "-m", "unittest", "-q"], cwd=ROOT / "evals" / "interview" / "retry",
                                capture_output=True, text=True, env={**os.environ, "PYTHONDONTWRITEBYTECODE": "1"})
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_each_question_has_its_answer_and_a_way_out(self):
        questions = [*EXPECT["first_question"], *EXPECT["finish"]]
        for project in EXPECT["projects"].values():
            questions += [item for items in project["requirements"].values() for item in items] + project.get("assumption", [])
            questions += project.get("shared", [])
            for case in project.get("saved", {}).values():
                questions += [*([case["still_open"]] if "still_open" in case else []), *case.get("shared", [])]
                questions += [item for items in case.get("requirements", {}).values() for item in items]
                self.assertLessEqual(set(case.get("card", {})), {*project["topics"], *case.get("topics", {})})
            self.assertLessEqual(set(project["settled"]) | set(project["card"]), set(project["topics"]))
            # Each answer on the card is a requirement that a reviewed plan must follow.
            checked = {item["topic"] for items in [*project["requirements"].values(), project.get("shared", [])] for item in items if "topic" in item}
            self.assertLessEqual(set(project["card"]), checked)
        for question in questions:
            self.assertIn(question["answer"], question["options"][:-1])
            self.assertLessEqual(set(question.get("accept", [])), set(question["options"]))
            self.assertEqual(question["options"][-1], "the text does not say")


if __name__ == "__main__":
    unittest.main()
