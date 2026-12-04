import fcntl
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
HELPER = SKILL / "shogun.py"
FAKE = '''#!/usr/bin/env python3
import json, os, sys
from pathlib import Path
base = Path(os.environ["SHOGUN_FIXTURE"])
role = Path(sys.argv[0]).name
payload = json.loads((base / role).read_text())
prompt = sys.stdin.read()
with (base / "calls").open("a") as f:
    print(json.dumps([role, sys.argv[1:], prompt, os.getcwd()]), file=f)
if role == "claude":
    (base / "claude-env").write_text(json.dumps(os.environ.get("CLAUDE_CODE_EFFORT_LEVEL")))
for event in payload.pop("events", []):
    print(json.dumps(event), flush=True)
if "exit" in payload:
    sys.exit(payload["exit"])
if "error" in payload:
    if role == "claude":
        print(json.dumps({"result":payload["error"]}))
    else:
        print(payload["error"], file=sys.stderr)
    sys.exit(1)
if "during" in payload:
    Path(payload.pop("during")).write_text("new primary evidence")
if "delete" in payload:
    Path(payload.pop("delete")).unlink()
if "loop" in payload:
    link = Path(payload.pop("loop"))
    link.unlink()
    link.symlink_to(link.name)
if "lock" in payload:
    os.chmod(payload.pop("lock"), 0)
if "replace" in payload:
    target, text = payload.pop("replace")
    Path(target).write_text(text)
if role == "claude":
    print(json.dumps({"subtype":"success","structured_output":payload}))
else:
    Path(sys.argv[sys.argv.index("-o")+1]).write_text(json.dumps(payload))
'''


class ShogunTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name).resolve()
        self.bin = self.root / "bin"
        self.bin.mkdir()
        for role in ["claude", "codex"]:
            executable = self.bin / role
            executable.write_text(FAKE)
            executable.chmod(0o700)
        self.project = self.root / "workspace with spaces"
        self.project.mkdir()
        self.env = {**os.environ, "PATH": str(self.bin) + os.pathsep + os.environ["PATH"],
                    "SHOGUN_FIXTURE": str(self.root), "SHOGUN_REVIEWER": "configured-reviewer"}
        for name in ["SHOGUN_PLANNER", "SHOGUN_PLANNER_EFFORT", "SHOGUN_REVIEWER_EFFORT"]:
            self.env.pop(name, None)
        self.task = 'Plan a change. Treat $(touch injected) and "quoted" as text.'
        self.run = Path(self.cli("init", "--reviewer", "requested-reviewer", stdin=self.task)["run"])

    def cli(self, *args, stdin=None, ok=True, helper=HELPER):
        result = subprocess.run([sys.executable, str(helper), *map(str, args)], cwd=self.project,
                                env=self.env, input=stdin, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertEqual(result.returncode, 2, result.stdout)
        return result.stderr

    def reply(self, role, **payload):
        (self.root / role).write_text(json.dumps(payload))

    def state(self):
        return json.loads((self.run / "state.json").read_text())

    def archives(self, role):
        return sorted((self.run / "history").glob(f"{role}-*.json"))

    def calls(self):
        return [json.loads(line) for line in (self.root / "calls").read_text().splitlines()]

    def review(self, *findings, resolved=(), **extras):
        self.reply("codex", feedback="Independent reasoning", findings=list(findings),
                   resolved=list(resolved), **extras)
        return self.cli("review", self.run)

    def test_multi_round_handoff_and_recovery(self):
        source = self.run / "sources" / "RFC notes.md"
        source.write_text("Old export is binding.")
        def draft(text, message):
            self.reply("claude", plan=text, message=message, requests=[])
            return self.cli("draft", self.run)
        draft("# draft 1", "Check related clients")
        self.cli("draft", self.run)
        issue = {"id": "compat", "level": "major", "detail": "Old clients break"}
        optional = {"id": "docs", "level": "medium", "detail": "Add an example"}
        self.assertEqual(self.review(issue, optional)["status"], "revise")
        draft("# draft 2", "More evidence")
        self.assertEqual(self.review()["findings"], [issue, optional])
        draft("# draft 3", "Client fixture attached")
        result = self.review(resolved=[{"id": "compat", "reason": "Old client now tested"}])
        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["findings"], [optional])
        self.assertEqual(result, self.cli("review", self.run))
        self.assertEqual(result, self.cli("status", self.run))
        self.assertEqual(len(list((self.run / "history").glob("*.json"))), 6)
        calls = self.calls()
        self.assertEqual([x[0] for x in calls], ["claude", "codex"] * 3)
        for role, argv, prompt, cwd in calls:
            self.assertEqual(cwd, str(self.project))
            self.assertIn(self.task.replace('"', '\\"'), prompt)
            self.assertIn("RFC notes.md", prompt)
            self.assertNotIn("--ignore-user-config", argv)
            self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
            if role == "codex":
                self.assertEqual(argv[argv.index("--sandbox") + 1], "read-only")
                self.assertIn("--json", argv)
                self.assertIn("requested-reviewer", argv)
                self.assertIn('model_reasoning_effort="xhigh"', argv)
            else:
                self.assertIn("claude-opus-5-5", argv)
        self.assertFalse((self.project / "injected").exists())
        self.assertEqual((self.run / "plan.md").read_text(), "# draft 3")
        source.write_text("The compatibility requirement changed.")
        self.assertEqual(self.cli("status", self.run)["status"], "draft")

    def test_missing_data_in_both_roles(self):
        self.reply("claude", plan="", message="Missing evidence", requests=["Grant access to RFC 14"])
        self.assertEqual(self.cli("draft", self.run)["status"], "needs_input")
        self.assertEqual(self.cli("review", self.run)["requests"], ["Grant access to RFC 14"])
        (self.run / "context.md").write_text("User provided RFC 14")
        self.reply("claude", plan="A draft", message="RFC read", requests=[])
        self.cli("draft", self.run)
        access = {"level": "access", "id": "A1", "detail": "Need production client support matrix"}
        result = self.review(access)
        self.assertEqual(result["status"], "needs_input")
        self.assertEqual(result["requests"], [access["detail"]])
        (self.run / "context.md").write_text("RFC 14 and support matrix supplied")
        self.assertEqual(self.review()["status"], "needs_input")
        (self.run / "context.md").write_text("Discuss A1 with reviewer")
        self.assertEqual(self.review(resolved=[{"id":"A1","reason":"Matrix verified"}])["status"], "reviewed")

    def test_reviewer_supplies_evidence_before_draft(self):
        self.reply("claude", plan="", message="Need policy", requests=["Find RFC-10"])
        self.assertEqual(self.cli("draft", self.run)["status"], "needs_input")
        self.reply("codex", feedback="RFC-10 section 2 supports old clients", requests=[])
        evidence = self.cli("consult", self.run, stdin="Read RFC-10 with your connector")
        self.assertEqual(evidence["status"], "researched")
        self.assertTrue(Path(evidence["evidence"]).is_file())
        self.assertEqual(evidence, self.cli("consult", self.run, stdin="Read RFC-10 with your connector"))
        self.assertEqual(self.cli("status", self.run)["status"], "needs_input")
        (self.run / "context.md").write_text(evidence["feedback"])
        self.reply("claude", plan="Retain old clients", message="RFC verified", requests=[])
        self.cli("draft", self.run)
        self.assertEqual(self.review()["status"], "reviewed")
        self.assertEqual([x[0] for x in self.calls()], ["claude", "codex", "claude", "codex"])

    def test_same_text_new_author_reason_reaches_reviewer(self):
        (self.run / "plan.md").write_text("Unchanged plan")
        self.review({"id":"F","level":"major","detail":"Need rationale"})
        self.reply("claude", plan="Unchanged plan", message="The RFC explicitly permits it.", requests=[])
        self.cli("draft", self.run)
        self.assertEqual(self.review(resolved=[{"id":"F","reason":"RFC confirms it"}])["status"], "reviewed")
        self.assertIn("RFC explicitly permits it", self.calls()[-1][2])

    def test_local_dataset_changes_and_missing_access(self):
        path = self.project / "partner matrix.txt"
        opened = self.cli("init", "--source", path, stdin="Plan using this matrix")
        self.assertEqual(opened["status"], "needs_input")
        self.assertIn(str(path), opened["requests"][0])
        self.run = Path(opened["run"])
        (self.run / "plan.md").write_text("Draft")
        self.assertEqual(self.cli("review", self.run)["status"], "needs_input")
        self.assertFalse((self.root / "calls").exists())
        path.write_text("version 1")
        self.assertEqual(self.review()["status"], "reviewed")
        self.assertEqual(self.cli("source", self.run, path)["status"], "reviewed")
        path.write_text("version 2")
        self.assertEqual(self.cli("status", self.run)["status"], "draft")
        path.unlink()
        self.assertEqual(self.cli("review", self.run)["status"], "needs_input")
        self.assertEqual(len(self.calls()), 1)

    def test_bad_output_and_changes_during_call(self):
        plan = self.run / "plan.md"
        plan.write_text("Draft")
        self.reply("codex", feedback="I approve!")
        self.assertIn("invalid response fields", self.cli("review", self.run, ok=False))
        self.reply("codex", feedback="Checked", findings=[], resolved=[{"id":"invented","reason":"ok"}])
        self.assertIn("invalid resolution", self.cli("review", self.run, ok=False))
        self.reply("codex", feedback="Checked", findings=[], resolved=[], during=str(plan))
        self.assertIn("changed during the call", self.cli("review", self.run, ok=False))
        self.assertEqual(self.cli("status", self.run)["status"], "draft")
        self.reply("claude", error="Please sign in")
        self.assertIn("Please sign in", self.cli("draft", self.run, ok=False))
        self.assertEqual(plan.read_text(), "new primary evidence")

    def test_recover_recorded_review_after_interruption(self):
        (self.run / "plan.md").write_text("Draft")
        self.assertEqual(self.review()["status"], "reviewed")
        review_id = self.state()["review"]["id"]
        (self.run / "state.json").write_text("{}")
        self.assertEqual(self.cli("review", self.run)["status"], "reviewed")
        self.assertEqual(len(self.calls()), 1)
        self.assertEqual(self.state()["review"]["id"], review_id)

    def test_reclassifying_a_finding_requires_resolving_it(self):
        plan = self.run / "plan.md"
        plan.write_text("Draft 1")
        major = {"id": "F1", "level": "major", "detail": "Old clients break"}
        self.assertEqual(self.review(major)["status"], "revise")
        first_id = self.state()["review"]["id"]
        plan.write_text("Draft 2")
        self.reply("codex", feedback="Minor now", findings=[{**major, "level": "low"}], resolved=[])
        self.assertIn("before reclassifying", self.cli("review", self.run, ok=False))
        self.assertEqual(self.state()["review"]["open"], [major])
        self.assertEqual(self.state()["review"]["id"], first_id)
        self.assertEqual(self.cli("status", self.run)["status"], "draft")
        self.assertEqual(len(self.archives("review")), 1)
        low = {"id": "F2", "level": "low", "detail": "Mention old clients in the notes"}
        result = self.review(low, resolved=[{"id": "F1", "reason": "Compatibility shim added"}])
        self.assertEqual(result["status"], "reviewed")
        self.assertEqual(result["findings"], [low])
        self.assertEqual(len(self.calls()), 3)
        self.assertIn("resolve it with a reason\nand open a new ID", self.calls()[-1][2])

    def test_replayed_review_keeps_its_recorded_id(self):
        plan = self.run / "plan.md"
        plan.write_text("Draft 1")
        self.review({"id": "F1", "level": "major", "detail": "Old clients break"})
        plan.write_text("Draft 2")
        earlier = (self.run / "state.json").read_bytes()
        self.assertEqual(self.review(resolved=[{"id": "F1", "reason": "Fixed"}])["status"], "reviewed")
        approved = self.state()["review"]["id"]
        bound = ["plan.md", "task.md", "context.md", "settings.json"]
        before = {name: (self.run / name).read_bytes() for name in bound}
        (self.run / "state.json").write_bytes(earlier)
        self.assertEqual(self.cli("review", self.run)["status"], "reviewed")
        self.assertEqual(self.state()["review"]["id"], approved)
        self.assertEqual(len(self.calls()), 2)
        self.assertEqual(before, {name: (self.run / name).read_bytes() for name in bound})
        legacy, = [path for path in self.archives("review")
                   if json.loads(path.read_text()).get("review_id") == approved]
        entry = json.loads(legacy.read_text())
        del entry["review_id"]
        legacy.write_text(json.dumps(entry))
        (self.run / "state.json").write_bytes(earlier)
        self.assertEqual(self.cli("review", self.run)["status"], "reviewed")
        self.assertNotEqual(self.state()["review"]["id"], approved)
        self.assertEqual(len(self.calls()), 2)

    def test_consult_answer_is_kept_when_inputs_change(self):
        context = self.run / "context.md"
        self.reply("codex", feedback="RFC-10 allows it", requests=[])
        first = self.cli("consult", self.run, stdin="What does RFC-10 say?")
        self.assertFalse(first["stale_inputs"])
        self.assertEqual(first, self.cli("consult", self.run, stdin="What does RFC-10 say?"))
        self.assertEqual(len(self.calls()), 1)
        self.reply("codex", feedback="Expensive research", requests=[], during=str(context))
        stale = self.cli("consult", self.run, stdin="Check the support matrix")
        self.assertTrue(stale["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertFalse(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "Expensive research")
        self.reply("codex", feedback="Matrix rechecked", requests=[])
        again = self.cli("consult", self.run, stdin="Check the support matrix")
        self.assertFalse(again["stale_inputs"])
        self.assertEqual(len(self.calls()), 3)
        self.assertNotEqual(again["evidence"], stale["evidence"])
        self.assertEqual(json.loads(Path(stale["evidence"]).read_text())["response"]["feedback"],
                         "Expensive research")
        self.reply("codex", feedback="Need the matrix", requests=["Attach the partner matrix"])
        self.cli("consult", self.run, stdin="Which partners need old clients?")
        status = self.cli("status", self.run)
        self.assertEqual(status["consult"]["requests"], ["Attach the partner matrix"])
        self.assertTrue(status["consult"]["current"])
        self.assertEqual(status["status"], "draft")
        self.reply("codex", feedback="Need more", requests=["  "])
        self.assertIn("empty research request", self.cli("consult", self.run, stdin="Anything else?", ok=False))
        self.assertEqual(len(self.archives("consult")), 4)

    def test_consult_answer_is_found_while_a_source_is_missing(self):
        matrix = self.project / "partner matrix.txt"
        matrix.write_text("version 1")
        self.cli("source", self.run, matrix)
        self.reply("codex", feedback="The matrix keeps old clients", requests=[], delete=str(matrix))
        self.assertTrue(self.cli("consult", self.run, stdin="Read the matrix")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn(str(matrix), status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "The matrix keeps old clients")

    def test_consult_answer_is_found_while_a_run_file_is_missing(self):
        context = self.run / "context.md"
        self.reply("codex", feedback="Kept despite the lost context", requests=[], delete=str(context))
        self.assertTrue(self.cli("consult", self.run, stdin="Read RFC-10")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn("Restore the run file", status["requests"][0])
        self.assertIn("context.md", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "Kept despite the lost context")

    def in_process(self, command, question=""):
        """Run the helper inside the test process, so file-system calls can be patched."""
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        self.addCleanup(os.chdir, os.getcwd())
        import argparse
        import io
        from unittest import mock
        import shogun
        with mock.patch("sys.stdin", io.StringIO(question)):
            return shogun.operate(argparse.Namespace(command=command, run=self.run))

    def test_a_vanished_nested_source_folder_blocks_review(self):
        from unittest import mock
        nested = self.run / "sources" / "exports" / "sources"
        nested.mkdir(parents=True)
        (nested / "matrix.txt").write_text("version 1")
        (self.run / "plan.md").write_text("Draft")
        real_scandir = os.scandir
        def vanishing(path):
            if Path(path) == nested:
                raise FileNotFoundError(2, "No such file or directory", str(path))
            return real_scandir(path)
        with mock.patch("os.scandir", vanishing):
            result = self.in_process("review")
        self.assertEqual(result["status"], "needs_input")
        self.assertIn(f"source folder {nested}", result["requests"][0])
        self.assertFalse((self.root / "calls").exists())

    def test_a_looping_source_link_asks_for_access(self):
        matrix = self.project / "partner matrix.txt"
        matrix.write_text("version 1")
        self.cli("source", self.run, matrix)
        (self.run / "plan.md").write_text("Draft")
        link, = (self.run / "sources").glob("*partner matrix.txt")
        self.reply("codex", feedback="The matrix keeps old clients", requests=[], loop=str(link))
        self.assertTrue(self.cli("consult", self.run, stdin="Read the matrix")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn(f"registered source {link}", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "The matrix keeps old clients")
        self.assertEqual(self.review()["status"], "needs_input")
        self.assertEqual(len(self.calls()), 1)

    def test_text_that_is_not_utf8_asks_for_a_repair(self):
        settings = self.run / "settings.json"
        broken = settings.read_text().replace('"xhigh"', '"\\ud800"', 1)
        self.assertIn("\\ud800", broken)
        self.reply("codex", feedback="Answer before the bad edit", requests=[], replace=[str(settings), broken])
        self.assertTrue(self.cli("consult", self.run, stdin="Question")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn("not valid UTF-8 text", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "Answer before the bad edit")
        self.assertEqual(len(self.calls()), 1)
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        import shogun
        self.assertEqual(shogun.shown("bad \udcff name"), "bad \\udcff name")

    def test_source_read_errors_ask_for_access(self):
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        import errno
        from unittest import mock
        import shogun
        source = self.run / "sources" / "matrix.txt"
        source.write_text("version 1")
        real_open = Path.open
        def failing_open(path, *args, **kwargs):
            if path == source:
                raise OSError(errno.EIO, "Input/output error")
            return real_open(path, *args, **kwargs)
        with mock.patch.object(Path, "open", failing_open):
            with self.assertRaises(shogun.InputUnavailable) as raised:
                shogun.packet(self.run)
        self.assertIn(str(source), str(raised.exception))
        self.assertIn("Input/output error", str(raised.exception))

    def test_consult_answer_is_found_after_a_source_metadata_error(self):
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        self.addCleanup(os.chdir, os.getcwd())
        import argparse
        import errno
        import io
        from unittest import mock
        import shogun
        source = self.run / "sources" / "matrix.txt"
        source.write_text("version 1")
        broken, calls = [], []
        def answer(role, data, prompt, log):
            calls.append(role)
            broken.append(True)
            return ({"feedback": "The matrix keeps old clients", "requests": []},
                    {"elapsed_seconds": 0.0, "prompt_bytes": len(prompt), "tool_actions": 0})
        real_stat = Path.stat
        def failing_stat(path, *args, **kwargs):
            if broken and path == source:
                raise OSError(errno.EIO, "Input/output error")
            return real_stat(path, *args, **kwargs)
        def run(command, question=""):
            with mock.patch("sys.stdin", io.StringIO(question)):
                return shogun.operate(argparse.Namespace(command=command, run=self.run))
        with mock.patch.object(shogun, "call_model", answer), mock.patch.object(Path, "stat", failing_stat):
            self.assertTrue(run("consult", "Read the matrix")["stale_inputs"])
            status = run("status")
        self.assertEqual(status["status"], "needs_input")
        self.assertIn(f"registered source {source}", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "The matrix keeps old clients")
        self.assertEqual(calls, ["consult"])

    @unittest.skipIf(os.geteuid() == 0, "root ignores file permissions")
    def test_unreadable_source_folder_blocks_review(self):
        folder = self.run / "sources" / "exports"
        folder.mkdir()
        (folder / "matrix.txt").write_text("version 1")
        (self.run / "plan.md").write_text("Draft")
        self.addCleanup(folder.chmod, 0o700)
        self.reply("codex", feedback="The matrix keeps old clients", requests=[], lock=str(folder))
        self.assertTrue(self.cli("consult", self.run, stdin="Read the exports")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn(f"source folder {folder}", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "The matrix keeps old clients")
        self.assertEqual(self.review()["status"], "needs_input")
        self.assertEqual(len(self.calls()), 1)

    @unittest.skipIf(os.geteuid() == 0, "root ignores file permissions")
    def test_consult_answer_is_found_while_a_source_is_unreadable(self):
        matrix = self.project / "partner matrix.txt"
        matrix.write_text("version 1")
        self.cli("source", self.run, matrix)
        self.addCleanup(matrix.chmod, 0o600)
        self.reply("codex", feedback="The matrix keeps old clients", requests=[], lock=str(matrix))
        self.assertTrue(self.cli("consult", self.run, stdin="Read the matrix")["stale_inputs"])
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "needs_input")
        self.assertIn("Restore read access to the registered source", status["requests"][0])
        self.assertIn("partner matrix.txt", status["requests"][0])
        self.assertIsNone(status["consult"]["current"])
        evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
        self.assertEqual(evidence["response"]["feedback"], "The matrix keeps old clients")
        self.assertEqual(len(self.calls()), 1)

    def test_consult_answer_is_found_while_settings_are_invalid(self):
        settings = self.run / "settings.json"
        valid = settings.read_text()
        for broken in ["{}", "null"]:
            self.reply("codex", feedback=f"Answer while settings were {broken}", requests=[],
                       replace=[str(settings), broken])
            self.assertTrue(self.cli("consult", self.run, stdin=f"Question {broken}")["stale_inputs"])
            status = self.cli("status", self.run)
            self.assertEqual(status["status"], "needs_input")
            self.assertIn("Repair settings.json", status["requests"][0])
            self.assertIsNone(status["consult"]["current"])
            evidence = json.loads(Path(status["consult"]["evidence"]).read_text())
            self.assertEqual(evidence["response"]["feedback"], f"Answer while settings were {broken}")
            settings.write_text(valid)
        self.assertEqual(len(self.calls()), 2)
        settings.write_text("{}")
        self.assertIn("Repair settings.json", self.cli("consult", self.run, stdin="Blocked")["requests"][0])
        self.assertEqual(len(self.calls()), 2)

    def test_consults_are_ordered_by_sequence_not_time(self):
        for number in (1, 2):
            self.reply("codex", feedback=f"Answer {number}", requests=[])
            self.cli("consult", self.run, stdin=f"Question {number}")
        self.assertEqual(self.cli("status", self.run)["consult"]["question"], "Question 2")
        self.assertEqual(self.cli("consult", self.run, stdin="Question 1")["feedback"], "Answer 1")
        self.assertEqual(self.cli("status", self.run)["consult"]["question"], "Question 1")
        numbers = sorted(json.loads(path.read_text())["sequence"] for path in self.archives("consult"))
        self.assertEqual(numbers, [1, 2])
        self.assertEqual(self.state()["consult"]["sequence"], 3)
        self.assertEqual(len(self.calls()), 2)

    def test_consult_answer_is_found_after_an_interrupted_state_write(self):
        self.reply("codex", feedback="First answer", requests=[])
        self.cli("consult", self.run, stdin="First question")
        before = (self.run / "state.json").read_bytes()
        self.reply("codex", feedback="Second answer", requests=[], during=str(self.run / "context.md"))
        self.cli("consult", self.run, stdin="Second question")
        (self.run / "state.json").write_bytes(before)
        consult = self.cli("status", self.run)["consult"]
        self.assertEqual(consult["question"], "Second question")
        self.assertFalse(consult["current"])
        self.assertEqual(json.loads(Path(consult["evidence"]).read_text())["response"]["feedback"],
                         "Second answer")
        self.assertEqual(len(self.calls()), 2)

    def test_replayed_consult_with_a_blank_request_is_rejected(self):
        self.reply("codex", feedback="Valid answer", requests=["Attach the matrix"])
        self.cli("consult", self.run, stdin="First question")
        before = (self.run / "state.json").read_bytes()
        self.reply("codex", feedback="Answer from an older helper", requests=[])
        legacy = Path(self.cli("consult", self.run, stdin="Second question")["evidence"])
        entry = json.loads(legacy.read_text())
        entry["response"]["requests"] = ["  "]
        del entry["sequence"]
        legacy.write_text(json.dumps(entry))
        (self.run / "state.json").write_bytes(before)
        self.assertIn("empty research request",
                      self.cli("consult", self.run, stdin="Second question", ok=False))
        self.assertEqual(len(self.calls()), 2)
        consult = self.cli("status", self.run)["consult"]
        self.assertEqual(consult["question"], "First question")
        self.assertEqual(consult["requests"], ["Attach the matrix"])

    def test_codex_progress_log_keeps_metadata_only(self):
        (self.run / "plan.md").write_text("Draft")
        secret = "PRIVATE-MARKER"
        command = {"id": "1", "type": "command_execution", "command": f"cat {secret}"}
        events = [
            {"type": "thread.started", "thread_id": "t1"},
            {"type": "item.started", "item": command},
            {"type": "item.completed", "item": {**command, "aggregated_output": secret, "exit_code": 0}},
            {"type": "item.completed", "item": {"id": "2", "type": "agent_message", "text": secret}},
            {"type": "item.completed", "item": {"id": "3", "type": "todo_list", "items": [{"text": secret}]}},
            {"type": "item.completed", "item": {"id": "4", "type": "error", "message": secret}},
            {"type": "item.completed", "item": {"id": "5", "type": "collab_tool_call", "prompt": secret}},
            {"type": "turn.completed", "usage": {"input_tokens": 1}},
        ]
        self.assertEqual(self.review(events=events)["status"], "reviewed")
        log, = (self.run / "history").glob("review-*.progress.jsonl")
        lines = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual(len(lines), 9)
        self.assertNotIn(secret, log.read_text())
        self.assertEqual(lines[0]["type"], "attempt.started")
        self.assertEqual([line["item"] for line in lines[1:]],
                         [None, "command_execution", "command_execution", "agent_message",
                          "todo_list", "error", "collab_tool_call", None])
        self.assertTrue(all(set(line) <= {"t", "m", "type", "item", "attempt", "call"} for line in lines))
        archive, = self.archives("review")
        self.assertEqual(json.loads(archive.read_text())["tool_actions"], 2)
        progress = self.cli("progress", self.run)
        self.assertEqual((progress["status"], progress["role"], progress["tool_actions"]),
                         ("answered", "review", 2))
        self.assertEqual(progress["seconds_since_last_event"], 0)

    def test_every_new_archive_records_its_cost(self):
        self.reply("claude", plan="Draft", message="Ready", requests=[])
        self.cli("draft", self.run)
        self.review()
        self.reply("codex", feedback="RFC-10 allows it", requests=[])
        self.cli("consult", self.run, stdin="What does RFC-10 say?")
        calls = self.calls()
        for number, role in enumerate(["draft", "review", "consult"]):
            entry = json.loads(self.archives(role)[0].read_text())
            self.assertIsInstance(entry["elapsed_seconds"], float)
            self.assertEqual(entry["prompt_bytes"], len(calls[number][2].encode()))
            self.assertEqual(entry["tool_actions"], None if role == "draft" else 0)
        self.assertFalse(list((self.run / "history").glob("draft-*.progress.jsonl")))

    def test_a_retry_counts_only_its_own_actions(self):
        (self.run / "plan.md").write_text("Draft")
        def done(kind):
            return {"type": "item.completed", "item": {"id": kind, "type": kind}}
        self.reply("codex", error="Network dropped", events=[done("command_execution")])
        self.assertIn("Network dropped", self.cli("review", self.run, ok=False))
        self.assertEqual(self.review(events=[done("web_search")])["status"], "reviewed")
        archive, = self.archives("review")
        self.assertEqual(json.loads(archive.read_text())["tool_actions"], 1)
        log, = (self.run / "history").glob("review-*.progress.jsonl")
        self.assertEqual(log.read_text().count('"attempt.started"'), 2)
        progress = self.cli("progress", self.run)
        self.assertEqual((progress["attempt"], progress["tool_actions"]), (2, 1))

    def test_a_failed_call_reports_codex_reason_but_logs_metadata_only(self):
        (self.run / "plan.md").write_text("Draft")
        for event in [{"type": "turn.failed", "error": {"message": "Quota exhausted for gpt-6.2-astra"}},
                      {"type": "error", "message": "Stream disconnected: quota exhausted"}]:
            self.reply("codex", events=[event], exit=1)
            self.assertIn("uota exhausted", self.cli("review", self.run, ok=False))
        log, = (self.run / "history").glob("review-*.progress.jsonl")
        self.assertNotIn("uota", log.read_text())
        self.assertEqual([line["type"] for line in map(json.loads, log.read_text().splitlines())],
                         ["attempt.started", "turn.failed", "attempt.started", "error"])

    def test_progress_while_a_log_is_being_created(self):
        history = self.run / "history"
        history.mkdir()
        log = history / "review-0123.progress.jsonl"
        log.write_text("")
        self.assertEqual(self.cli("progress", self.run), {"status": "starting"})
        log.write_text('{"t": 1, "m": 1, "type": "attempt.st')
        self.assertEqual(self.cli("progress", self.run), {"status": "starting"})
        log.write_text(json.dumps({"t": 1, "m": 1, "type": "attempt.started", "attempt": 1, "call": 1}) + "\n")
        progress = self.cli("progress", self.run)
        self.assertEqual((progress["status"], progress["attempt"], progress["role"]),
                         ("running_or_failed", 1, "review"))

    def test_progress_ignores_wall_clock_changes(self):
        import time
        history = self.run / "history"
        history.mkdir()
        wall, steady = time.time(), time.clock_gettime(time.CLOCK_MONOTONIC)
        def write(name, call, events):
            lines = [{"type": "attempt.started", "attempt": 1, "call": call, **events[0]}] + events[1:]
            (history / name).write_text("".join(json.dumps(line) + "\n" for line in lines))
        # The finished review was logged with a wall clock far ahead of the active consult's.
        write("review-old.progress.jsonl", 1, [{"t": wall + 5000, "m": steady - 100},
                                               {"t": wall + 5010, "m": steady - 90, "type": "turn.completed"}])
        (history / "review-old.json").write_text("{}")
        write("consult-new.progress.jsonl", 2, [{"t": wall - 5000, "m": steady - 30},
                                                {"t": wall - 4990, "m": steady - 20, "type": "item.completed",
                                                 "item": "web_search"}])
        os.utime(history / "review-old.progress.jsonl", (wall + 5000, wall + 5000))
        progress = self.cli("progress", self.run)
        self.assertEqual((progress["status"], progress["role"], progress["call"], progress["tool_actions"]),
                         ("running_or_failed", "consult", 2, 1))
        self.assertTrue(29 <= progress["elapsed_seconds"] <= 40, progress)
        self.assertTrue(19 <= progress["seconds_since_last_event"] <= 30, progress)
        self.reply("codex", feedback="Next answer", requests=[])
        self.cli("consult", self.run, stdin="Another question")
        latest = self.cli("progress", self.run)
        self.assertEqual((latest["status"], latest["role"], latest["call"]), ("answered", "consult", 3))

    def test_draft_child_gets_the_requested_effort_only(self):
        self.env["CLAUDE_CODE_EFFORT_LEVEL"] = "low"
        settings = self.run / "settings.json"
        settings.write_text(json.dumps({**json.loads(settings.read_text()), "planner_effort": "high"}))
        self.reply("claude", plan="Draft", message="Ready", requests=[])
        self.cli("draft", self.run)
        argv = self.calls()[-1][1]
        self.assertEqual(argv[argv.index("--effort") + 1], "high")
        self.assertIsNone(json.loads((self.root / "claude-env").read_text()))

    def test_existing_approvals_survive_an_upgrade(self):
        skill = self.root / "skill copy"
        shutil.copytree(SKILL, skill, ignore=shutil.ignore_patterns("__pycache__"))
        helper = skill / "shogun.py"
        (self.run / "plan.md").write_text("Draft")
        self.reply("codex", feedback="Approved", findings=[], resolved=[])
        self.assertEqual(self.cli("review", self.run, helper=helper)["status"], "reviewed")
        approved = self.state()["review"]["id"]
        old = "You are the independent expert reviewing a plan"
        helper.write_text(helper.read_text().replace(old, "You are the upgraded expert reviewing a plan"))
        self.assertNotIn(old, helper.read_text())
        self.assertEqual(self.cli("status", self.run, helper=helper)["status"], "reviewed")
        self.assertEqual(self.cli("review", self.run, helper=helper)["status"], "reviewed")
        self.assertEqual(self.state()["review"]["id"], approved)
        self.assertEqual(len(self.calls()), 1)

    def test_progress_before_any_call(self):
        self.assertEqual(self.cli("progress", self.run), {"status": "no_calls"})
        typo = self.run.parent / "no-such-run"
        self.assertIn("expected a Shogun run directory", self.cli("progress", typo, ok=False))

    def test_lock_and_pending_draft(self):
        with (self.run / ".lock").open("a") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX)
            self.assertIn("another Shogun call", self.cli("review", self.run, ok=False))
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        import shogun
        data, before = shogun.packet(self.run)
        data["documents"]["plan.md"] = "Recovered"
        after = shogun.fingerprint(data)
        pending = {"before":before, "after":after, "plan":"Recovered",
                   "author":{"digest":after, "review_id":None, "message":"saved", "requests":[]}}
        (self.run / "state.json").write_text(json.dumps({"pending_draft":pending}))
        self.assertEqual(self.cli("draft", self.run)["author_message"], "saved")
        self.assertFalse((self.root / "calls").exists())
        self.assertEqual((self.run / "plan.md").read_text(), "Recovered")

    def test_install_idempotence_and_conflict(self):
        skills = self.root / "skills"
        cmd = [sys.executable, str(ROOT / "install.py"), str(skills)]
        for _ in range(2):
            subprocess.run(cmd, check=True, capture_output=True)
        installed = skills / "shogun"
        self.assertEqual(installed.resolve(), SKILL)
        self.assertTrue((installed / "SKILL.md").read_text().startswith("---\nname: shogun\n"))
        self.assertTrue((installed / "shogun.py").is_file())
        installed.unlink()
        installed.mkdir()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
        self.assertFalse(installed.is_symlink())


if __name__ == "__main__":
    unittest.main()
