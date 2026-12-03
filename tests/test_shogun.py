import fcntl
import json
import os
from pathlib import Path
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
if "error" in payload:
    print(json.dumps({"result":payload["error"]}))
    sys.exit(1)
if "during" in payload:
    Path(payload.pop("during")).write_text("new primary evidence")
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

    def cli(self, *args, stdin=None, ok=True):
        result = subprocess.run([sys.executable, str(HELPER), *map(str, args)], cwd=self.project,
                                env=self.env, input=stdin, text=True, capture_output=True)
        if ok:
            self.assertEqual(result.returncode, 0, result.stderr)
            return json.loads(result.stdout)
        self.assertNotEqual(result.returncode, 0)
        return result.stderr

    def reply(self, role, **payload):
        (self.root / role).write_text(json.dumps(payload))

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
        (self.run / "state.json").write_text("{}")
        self.assertEqual(self.cli("review", self.run)["status"], "reviewed")
        self.assertEqual(len(self.calls()), 1)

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
