import fcntl
import json
import os
import shutil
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
if role == "claude":
    envelope = payload.pop("envelope", {})
    print(json.dumps({"subtype":"success","structured_output":payload, **envelope}))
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
        for name in ["SHOGUN_PLANNER", "SHOGUN_PLANNER_EFFORT", "SHOGUN_REVIEWER_EFFORT",
                     "CLAUDE_EFFORT", "CLAUDE_CODE_EFFORT_LEVEL"]:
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

    def test_planner_effort_inherit(self):
        base = dict(self.env)
        def effort(*flags, helper=HELPER, **env):
            self.env = {**base, **env}
            run = Path(self.cli("init", *flags, stdin="task", helper=helper)["run"])
            return run, json.loads((run / "settings.json").read_text())["planner_effort"]
        inherit = ("--planner-effort", "inherit")
        self.assertEqual(effort(*inherit, CLAUDE_EFFORT="medium", CLAUDE_CODE_EFFORT_LEVEL="low")[1], "medium")
        self.assertEqual(effort(*inherit, SHOGUN_PLANNER_EFFORT="high", CLAUDE_CODE_EFFORT_LEVEL="low")[1], "low")
        run, value = effort(SHOGUN_PLANNER_EFFORT="inherit", CLAUDE_EFFORT="medium")
        self.assertEqual(value, "medium")
        self.assertEqual(effort("--planner-effort", "xhigh", CLAUDE_EFFORT="medium")[1], "xhigh")
        self.assertEqual(effort(CLAUDE_EFFORT="medium")[1], "high")
        copy = self.root / "skill copy"
        shutil.copytree(SKILL, copy, ignore=shutil.ignore_patterns("__pycache__"))
        skill = copy / "SKILL.md"
        skill.write_text(skill.read_text().replace("effort: high", "effort: max", 1))
        self.assertEqual(effort(*inherit, helper=copy / "shogun.py")[1], "max")
        self.env = {**base, "CLAUDE_EFFORT": "low"}
        self.cli("status", run)
        self.assertEqual(json.loads((run / "settings.json").read_text())["planner_effort"], "medium")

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
        second = self.review()
        self.assertEqual(second["findings"], [issue, optional])
        self.assertNotIn("stuck", second)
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
            self.assertNotIn("--no-session-persistence", argv)
            self.assertNotIn("--dangerously-bypass-approvals-and-sandbox", argv)
            self.assertIn("A plan is the set of decisions an executor cannot make alone.", prompt)
            self.assertIn("Write every text field in English, unless context.md records another file language", prompt)
            self.assertNotIn("in the user's language", prompt)
            if role == "codex":
                self.assertIn("Unlikely misuse that the plan's non-goals leave out is low at most.", prompt)
                self.assertIn("Treat an unapproved dependency or service as scope expansion", prompt)
                self.assertEqual(argv[argv.index("--sandbox") + 1], "read-only")
                # The reviewer keeps the user's Codex configuration, and gets no saved memory of other sessions.
                self.assertEqual(argv[:argv.index("exec")],
                                 ["--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories"])
                self.assertEqual(argv[argv.index("agents.enabled=false") - 1], "-c")
                self.assertEqual(argv[argv.index("memories.generate_memories=false") - 1], "-c")
                self.assertIn("--json", argv)
                self.assertIn("requested-reviewer", argv)
                self.assertIn('model_reasoning_effort="xhigh"', argv)
            else:
                self.assertIn("claude-opus-5-6", argv)
                self.assertEqual(argv[argv.index("--disallowedTools") + 1], "Edit,Write,NotebookEdit")
        self.assertFalse((self.project / "injected").exists())
        self.assertEqual((self.run / "plan.md").read_text(), "# draft 3")
        source.write_text("The compatibility requirement changed.")
        self.assertEqual(self.cli("status", self.run)["status"], "draft")

    def test_repeated_blocker_is_flagged(self):
        context = self.run / "context.md"
        def note(heading, line):
            context.write_text(context.read_text().replace(f"## {heading}\n", f"## {heading}\n{line}\n", 1))
        def check(expected_stuck, count, *findings):
            result = self.review(*findings)
            self.assertEqual(result["status"], "revise")
            self.assertEqual(result.get("stuck"), expected_stuck)
            self.assertEqual(self.state()["review"]["streaks"]["loop"], count)
        notes = self.run / "sources" / "notes.md"
        notes.write_text("v1")
        (self.run / "plan.md").write_text("# v1")
        loop = {"id": "loop", "level": "major", "detail": "The retry loops forever"}
        check(None, 1, loop)
        note("Background", "Research note.")
        check(None, 1)
        notes.write_text("v2")
        check(None, 1)
        (self.run / "plan.md").write_text("# v2")
        check(None, 2)
        note("Clarifications (exact, in English)", "The user allows one retry.")
        status = self.cli("status", self.run)
        self.assertEqual(status["status"], "draft")
        self.assertNotIn("stuck", status)
        check(None, 1)
        (self.run / "plan.md").write_text("# v3")
        check(None, 2)
        note("Open questions", "- [x] How many retries? Decision: one.")
        check(None, 2)
        note("Author's responses to findings", "loop: bounded by the retry counter.")
        check(["loop"], 3)
        self.assertEqual(self.cli("status", self.run)["stuck"], ["loop"])
        notes.write_text("v3")
        check(["loop"], 3)

    def test_context_seed_and_language_check(self):
        context = (self.run / "context.md").read_text()
        for heading in ["Binding sources", "Background", "Clarifications (exact, in English)",
                        "Author's responses to findings", "Open questions"]:
            self.assertIn(f"## {heading}\n", context)
        self.assertEqual((self.run.parent / ".gitignore").read_text(), "*\n")
        self.reply("codex", feedback="Checked", requests=[])
        self.cli("consult", self.run, stdin="What applies?")
        self.assertIn("Write every text field in English", self.calls()[-1][2])
        self.assertNotIn("in the user's language", self.calls()[-1][2])
        check = [sys.executable, "-I", str(ROOT / "tests" / "language_check.py"), str(self.run)]
        russian = "\u041d\u0435 \u0431\u043e\u043b\u0435\u0435 20 \u0443\u0447\u0430\u0441\u0442\u043d\u0438\u043a\u043e\u0432."
        (self.run / "sources" / "brief.md").write_text(russian)
        (self.run / "plan.md").write_text("(Translated from Russian by the author.) At most 20 participants.")
        self.assertEqual(subprocess.run(check, capture_output=True).returncode, 0)
        (self.run / "plan.md").write_text(russian)
        (self.run / "history" / "note.json").write_text(json.dumps({"feedback": russian}))
        result = subprocess.run(check, capture_output=True, text=True)
        self.assertEqual(result.returncode, 1)
        self.assertIn("plan.md", result.stdout)
        self.assertIn("note.json", result.stdout)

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
        (self.run.parent / ".gitignore").write_text("*.tmp\n")
        opened = self.cli("init", "--source", path, stdin="Plan using this matrix")
        self.assertEqual((self.run.parent / ".gitignore").read_text(), "*.tmp\n*\n")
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

    def test_consult_answer_is_kept_when_inputs_change(self):
        context = self.run / "context.md"
        self.reply("codex", feedback="RFC-10 allows it", requests=[])
        first = self.cli("consult", self.run, stdin="What does RFC-10 say?")
        self.assertFalse(first["stale_inputs"])
        self.assertEqual(first, self.cli("consult", self.run, stdin="What does RFC-10 say?"))
        self.assertEqual(len(self.calls()), 1)
        argv = self.calls()[0][1]  # a consult keeps the user's configuration and gets no saved memory, as a review
        self.assertEqual(argv[:argv.index("exec")],
                         ["--disable", "multi_agent_v2", "--disable", "apps", "--disable", "memories"])
        self.assertEqual(argv[argv.index("memories.generate_memories=false") - 1], "-c")
        self.assertNotIn("--ignore-user-config", argv)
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

    def test_codex_progress_log_keeps_metadata_only(self):
        self.assertEqual(self.cli("progress", self.run), {"status": "no_calls"})
        typo = self.run.parent / "no-such-run"
        self.assertIn("expected a Shogun run directory", self.cli("progress", typo, ok=False))
        (self.run / "plan.md").write_text("Draft")
        secret = "PRIVATE-MARKER"
        command = {"id": "1", "type": "command_execution", "command": f"cat {secret}"}
        events = [
            {"type": "thread.started", "thread_id": "t1"},
            {"type": "item.started", "item": command},
            {"type": "item.completed", "item": {**command, "aggregated_output": secret, "exit_code": 0}},
            {"type": "item.completed", "item": {"id": "6", "type": "tool_call", "tool": "exec"}},  # wraps the command
            {"type": "item.completed", "item": {"id": "2", "type": "agent_message", "text": secret}},
            {"type": "item.completed", "item": {"id": "3", "type": "todo_list", "items": [{"text": secret}]}},
            {"type": "item.completed", "item": {"id": "4", "type": "error", "message": secret}},
            {"type": "item.completed", "item": {"id": "5", "type": "collab_tool_call", "prompt": secret}},
            {"type": "turn.completed", "usage": {"input_tokens": 1}},
        ]
        self.assertEqual(self.review(events=events)["status"], "reviewed")
        log, = (self.run / "history").glob("review-*.progress.jsonl")
        lines = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual(len(lines), 10)
        self.assertNotIn(secret, log.read_text())
        self.assertEqual(lines[0]["type"], "attempt.started")
        self.assertEqual([line["item"] for line in lines[1:]],
                         [None, "command_execution", "command_execution", "tool_call", "agent_message",
                          "todo_list", "error", "collab_tool_call", None])
        self.assertTrue(all(set(line) <= {"t", "m", "type", "item", "attempt", "call"} for line in lines))
        archive, = self.archives("review")
        saved = json.loads(archive.read_text())
        self.assertEqual((saved["tool_actions"], saved["input_tokens"], saved["cached_input_tokens"],
                          saved["output_tokens"]), (2, 1, None, None))
        progress = self.cli("progress", self.run)
        self.assertEqual((progress["status"], progress["role"], progress["tool_actions"]),
                         ("answered", "review", 2))
        self.assertEqual(progress["seconds_since_last_event"], 0)

    def test_draft_tokens_come_from_model_usage_and_stats_groups(self):
        envelope = {"usage": {"input_tokens": 1, "output_tokens": 1},
                    "modelUsage": {
                        "opus": {"inputTokens": 10, "cacheCreationInputTokens": 5,
                                 "cacheReadInputTokens": 100, "outputTokens": 7},
                        "haiku": {"inputTokens": 2, "cacheCreationInputTokens": 0,
                                  "cacheReadInputTokens": 3, "outputTokens": 1}}}
        self.reply("claude", plan="# draft", message="m", requests=[], envelope=envelope)
        self.cli("draft", self.run)
        saved = json.loads(self.archives("draft")[0].read_text())
        self.assertEqual((saved["input_tokens"], saved["cached_input_tokens"], saved["output_tokens"]),
                         (120, 103, 8))
        self.review(events=[{"type": "turn.completed",
                             "usage": {"input_tokens": 50, "cached_input_tokens": 0, "output_tokens": 4}}])
        groups = self.cli("stats", self.run, "--json")
        self.assertEqual(groups["drafts"]["calls"], 1)
        self.assertEqual(groups["drafts"]["tool_actions"], {"value": None, "measured": 0})
        self.assertEqual(groups["reviews"]["cached_input_tokens"], {"value": 0, "measured": 1})
        self.assertNotIn("input_tokens", groups["total"])
        self.assertEqual(groups["total"]["tool_actions"], {"value": 0, "measured": 1})

    def test_a_failed_call_reports_codex_reason_but_logs_metadata_only(self):
        (self.run / "plan.md").write_text("Draft")
        for event in [{"type": "turn.failed", "error": {"message": "Quota exhausted for gpt-6.3-astra"}},
                      {"type": "error", "message": "Stream disconnected: quota exhausted"}]:
            self.reply("codex", events=[event], exit=1)
            self.assertIn("uota exhausted", self.cli("review", self.run, ok=False))
        log, = (self.run / "history").glob("review-*.progress.jsonl")
        self.assertNotIn("uota", log.read_text())
        self.assertEqual([line["type"] for line in map(json.loads, log.read_text().splitlines())],
                         ["attempt.started", "turn.failed", "attempt.started", "error"])

    def test_memory_reaches_only_the_planner(self):
        note = self.root / "memory.json"
        note.write_text("planner-only fact")
        self.reply("claude", plan="# draft", message="Drafted", requests=[])
        self.cli("draft", self.run, "--memory", note)
        # Changed memory asks the planner again. The same memory reuses the draft.
        note.write_text("planner-only fact 2")
        self.cli("draft", self.run, "--memory", note)
        self.cli("draft", self.run, "--memory", note)
        self.review()
        first, planner, reviewer = self.calls()
        self.assertIn("planner-only fact 2", planner[2])
        self.assertIn("--no-session-persistence", planner[1])
        self.assertNotIn("planner-only fact", reviewer[2])
        self.assertFalse([path for path in self.run.rglob("*")
                          if path.is_file() and "planner-only fact" in path.read_text()])
        self.assertIn("unrecognized arguments", self.cli("review", self.run, "--memory", note, ok=False))
        note.write_text("\n")
        self.assertIn("--memory file is empty", self.cli("draft", self.run, "--memory", note, ok=False))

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

    def ask(self, *lines, heading="Open questions"):
        """Put lines under a heading of the seeded context.md; return the number of the first one."""
        context = self.run / "context.md"
        text = context.read_text()
        start = text.index(f"## {heading}\n") + len(f"## {heading}\n")
        context.write_text(text[:start] + "".join(line + "\n" for line in lines) + text[start:])
        return text[:start].count("\n") + 1

    def requests(self, command="status", stdin=None):
        result = self.cli(command, self.run, stdin=stdin)
        return result["status"], result["requests"]

    def test_an_open_question_holds_the_plan(self):
        seed = (self.run / "context.md").read_text()
        line = self.ask("Interview: in progress", "- [ ] May a customer cancel after shipping?",
                        "  Recommended: no. Acceptance: the cancel is refused.", "- [x] Settled", "- Assumption: log it.",
                        "> - [ ] a quoted line")
        held = (["The owner decides: May a customer cancel after shipping? Recommended: no. Acceptance: the cancel is "
                 f"refused. Answer in a Shogun session for this run (context.md line {line + 1})."])
        for command in ("status", "review", "draft"):
            self.assertEqual(self.requests(command), ("needs_input", held))
        (self.run / "plan.md").write_text("A plan")
        self.assertEqual(self.requests("review"), ("needs_input", held))
        self.assertFalse((self.root / "calls").exists())
        self.reply("codex", feedback="The policy allows it", requests=[])
        self.assertEqual(self.cli("consult", self.run, stdin="What does the policy say?")["status"], "researched")
        for marker in ("-  [ ]", "*\t[\t]", "+ []"):
            (self.run / "context.md").write_text(seed)
            self.ask(f"{marker} Who pays?")
            self.assertIn("Who pays?", self.requests()[1][0])
        (self.run / "context.md").write_text(seed)
        line = self.ask("- [ ]")
        self.assertEqual(self.requests(), ("needs_input", [f"Repair context.md line {line}: an open question without text."]))
        (self.run / "context.md").write_text(seed)
        self.ask("Interview: in progress", "- [x] Who pays? Decision: the customer.")
        self.assertIn("Continue the requirements interview", self.requests()[1][0])
        (self.run / "context.md").write_text(seed)
        self.ask("Interview: finished", "- [x] Who pays? Decision: the customer.")
        self.ask("- [ ] An item in another section", heading="Background")
        self.assertEqual(self.requests(), ("draft", []))

    def test_a_planner_request_waits_for_the_answer(self):
        self.reply("claude", plan="", message="Need a decision", requests=["Which client must keep working?"])
        self.assertEqual(self.requests("draft"), ("needs_input", ["Which client must keep working?"]))
        line = self.ask("- [ ] Which client must keep working?")
        both = ["Which client must keep working?",
                f"The owner decides: Which client must keep working? Answer in a Shogun session for this run (context.md line {line})."]
        self.assertEqual(self.requests("draft"), ("needs_input", both))
        self.assertEqual(len(self.calls()), 1)
        context = self.run / "context.md"
        context.write_text(context.read_text().replace("- [ ] Which", "- [x] Which")
                           .replace("## Author's", "> The old Android client.\n\n## Author's"))
        self.reply("claude", plan="# Keep the old client", message="Drafted", requests=[])
        self.assertEqual(self.requests("draft"), ("draft", []))
        self.assertEqual(len(self.calls()), 2)

    def test_a_review_from_before_the_rule_stands_and_nothing_new_starts(self):
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        import shogun
        (self.run / "plan.md").write_text("Draft")
        self.ask("- [ ] An old question")
        digest = shogun.packet(self.run)[1]
        review = {"digest": digest, "author_message": "", "open": [], "id": "r1"}
        (self.run / "state.json").write_text(json.dumps({"review": review}))
        self.assertEqual(self.requests(), ("reviewed", []))
        self.assertEqual(self.requests("review"), ("reviewed", []))
        status, requests = self.requests("draft")
        self.assertEqual(status, "needs_input")
        self.assertIn("An old question", requests[0])
        self.assertFalse((self.root / "calls").exists())
        self.assertEqual(self.state()["review"]["id"], "r1")
        major = {"id": "F1", "level": "major", "detail": "Old clients break"}
        (self.run / "state.json").write_text(json.dumps({"review": {**review, "open": [major]}}))
        self.assertEqual(self.requests()[0], "needs_input")

    def test_a_pending_draft_waits_while_a_question_is_open(self):
        sys.path.insert(0, str(SKILL))
        self.addCleanup(sys.path.remove, str(SKILL))
        import shogun
        data, before = shogun.packet(self.run)
        data["documents"]["plan.md"] = "Recovered"
        after = shogun.fingerprint(data)
        pending = {"before": before, "after": after, "plan": "Recovered",
                   "author": {"digest": after, "review_id": None, "message": "saved", "requests": []}}
        (self.run / "state.json").write_text(json.dumps({"pending_draft": pending}))
        self.ask("- [ ] A question asked after the draft started")
        self.assertEqual(self.requests()[0], "needs_input")
        self.assertNotIn("pending_draft", self.state())
        self.assertEqual((self.run / "plan.md").read_text(), "")
        self.assertFalse((self.root / "calls").exists())

    def test_install_idempotence_and_conflict(self):
        skills = self.root / "skills"
        cmd = [sys.executable, str(ROOT / "install.py")]
        env = {**os.environ, "CLAUDE_CONFIG_DIR": str(self.root)}
        for _ in range(2):
            subprocess.run(cmd, check=True, capture_output=True, env=env)
        installed = skills / "shogun"
        self.assertEqual(installed.resolve(), SKILL)
        self.assertTrue((installed / "SKILL.md").read_text().startswith("---\nname: shogun\n"))
        self.assertTrue((installed / "shogun.py").is_file())
        installed.unlink()
        installed.mkdir()
        self.assertNotEqual(subprocess.run(cmd, capture_output=True, env=env).returncode, 0)
        self.assertFalse(installed.is_symlink())


if __name__ == "__main__":
    unittest.main()
