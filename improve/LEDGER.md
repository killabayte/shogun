# Ledger

One entry per cycle, including `no change`, `inconclusive` and discarded candidates. Append at the end. Never edit an earlier entry. Write counts and causes in your own words; never copy text, IDs or names from a real run.

```markdown
## Cycle N, YYYY-MM-DD: <the change in a few words> (merged | discarded | inconclusive | no change)
Evidence: skill <commit>; <n> runs read, <n> rated, mean rating <x>; ideas used: <IDs>.
Earlier cycles: cycle <n> (#<pull request>) merged | discarded (<the owner's reason>) | inconclusive; field check: <figure> was <x>, is now <y>.
Cause: <your words>, seen in <n> runs.
Change: <files, one sentence>. Words the models read: <before> -> <after>.
Prediction: <figure, task or test; direction; what must not get worse; what would disprove it>.
Proof: <test name; eval labels; Astra's verdicts; the owner's changes to them>.
Result: <prediction true or false; decision>.
Calls: <claude -p> + <Codex>.
Field check to do: after <n> runs on the new version, expect <figure> to be <y>.
```

## Cycle 0, 2026-12-06: expert review and this folder (no change)
Evidence: skill d0cbbb5; no real runs read; `make test` passed (21 tests).
Earlier cycles: none.
Cause: two independent reviews of the code, prompts and eval kit (Fable 5.2 and Astra 6.2, maximum effort), then their check of this folder.
Change: added `improve/` and the `improve-shogun` project skill; no change to the Shogun skill. Words the models read: 2,312.
Prediction: none.
Proof: none.
Result: ideas I1 to I10 recorded in `IDEAS.md`; the review rounds are in `research/cycle-0/`.
Calls: 0 + 0 inside Shogun; the reviews ran outside it.
Field check to do: none.

## Kurama follow-up · 2026-12-18 (candidate)

I11 on e6a372e. Publish the existing caller contract in the README. No helper or prompt changes. Check the offline suite and Kurama’s approval and redraft paths. No live calls.

## Release 1.0.0 · 2026-12-19 (merged)

Earlier entry: the Kurama follow-up (I11) merged as #1. Merged since, outside a cycle: Astra 6.3 and the family table (#2), the planner default at `xhigh` (#3), the planner-only `draft --memory` (#4).
Cause: the pre-release review by Fable 5.2 and Astra 6.3 reproduced two defects. A standalone `init` left the run visible to the project's Git (I2). A recorded clarification line that starts with `## ` cut the rest of the section out of what Shogun and Kagami read.
Change: `init` makes sure `.shogun/plans/.gitignore` ends with a `*` line; step 4 of `SKILL.md` records clarifications as exact lines with `> ` before each, as Shinobi does; the installer follows `CLAUDE_CONFIG_DIR`; the judge command names Astra 6.3; CI selects Python 3.12. Words the models read: 2,390 -> 2,388.
Proof: `make test` (22 tests; two of them check the ignore file, new and with an existing rule). The quoting step is `unproven`.
Field check to do: in the runs of the next cycle, every recorded line under Clarifications starts with `> `.

## Codex 0.178 follow-up · 2026-12-19 (candidate)

Base a25b10c, outside a cycle. Issue #6.
Cause: Codex 0.178.0-alpha.5 added four item types to the `exec --json` stream (`tool_call`, `function_call_output`, `hook_prompt`, `sub_agent_activity` in `exec_events.rs`; the same list at 0.179.0), and the watch item asked if `TOOL_ITEMS` now misses a tool action. Live Codex turns on an invented fixture answered it. `gpt-6.3-astra` works in Code Mode and runs every command in a cell of the tool `exec`. A new thread reports the command as `command_execution` and each cell as a `tool_call` item for `exec`. One live turn had four cells for two commands: one cell looked at an image and one waited for a command. A list with `tool_call` would add one count for each cell.
Change: the list keeps its five types; the comment names the checked version, 0.179.0, and the reason; `test_codex_progress_log_keeps_metadata_only` sends the wrapper and still expects two actions. Words the models read: unchanged.
Known limit: a wait (`sleep`) or an image view (`view_image`) arrives only as `tool_call` and is not counted. The progress log keeps no tool name, so it cannot tell them from the wrapper.
Proof: `make test` (22 tests) on Python 3.9.6 and 3.14.4.
Field check to do: none.

## Reviewer tools follow-up · 2026-12-19 (candidate)

Base 2eb54f3, outside a cycle. Kagami issue #7, which asked for the same setting in each skill that starts Codex.
Cause: the reviewer got tools that a plan review does not need. A listing turn with Shogun's flags (Codex CLI 0.178.0-alpha.5, `gpt-6.3-astra`, effort low) held the six `collaboration` tools, which start and steer other agents, and `list_agent_models`. The account had no connected app, so the listing held no app tool. By the Codex source, an app tool that the app marks as read-only can run in `codex exec` with no approval, outside the sandbox. An enabled `multi_agent_v2` overrides `agents.enabled=false`.
Change: the review and consult calls carry `--disable multi_agent_v2`, `--disable apps` and `-c agents.enabled=false`. The README and the guide ask for Codex 0.145 or later, the first release with the key `agents.enabled`, and the README says that MCP tools stay available. The user's Codex configuration still applies: the reviewer keeps web search and the MCP servers that the user configured. Words the models read: unchanged.
Proof: `test_multi_round_handoff_and_recovery` checks the three settings, fails on 2eb54f3 and passes here; `make test` (22 tests); Niten's family suite and Kurama's family suite with this Shogun. With the new settings the same listing held no `collaboration` tool, and the turn used 16,187 input tokens against 18,159 before.
Field check to do: after a Codex upgrade, list the tools with the reviewer's flags.

## Existing options checks · 2026-12-20 (candidate)

Base b7ed82a, outside a cycle. Issue #9, the first of two pull requests. The skill does not change here.
Cause: the kit could not show whether a plan uses what a project already has. It drafts only through the CLI and never runs `review`.
Change: `evals/check.py` and `evals/checks/`. Three projects (a request that is already met, a setting for one environment, an option that misses a requirement) are planned by `draft` and by a session that writes the plan itself. Three fixed plans go through `review`: an avoidable service, the same service where a ten-second limit and the rules of the host make it necessary, and a sound plan that is longer than it has to be. One call without tools answers closed questions about the texts, with quotes; a script checks the quotes and compares the answers with `expect.json`. Words the models read: unchanged.
Baseline (the skill at b7ed82a): all six author plans were right, and both sound plans were `reviewed`. The avoidable service was blocked in none of three runs with the third version of the fixed plans and in two of three with the final one. Astra named the smaller option each time; the level decided. This is the failure that the second pull request addresses (I12).
Calibration: Astra found real flaws in the first versions of the fixed plans, among them a check that left a record in the live database, a retry interval that no check measured and a service whose start after a reboot nobody had settled. The retry worker and the cron command were then run in a scratch copy. Its review of the script showed wrong plans that a word search accepted, so closed questions replaced the search.
Known limits: the questions cover the decisions of these cases, not every way to be wrong. One call reads all texts of a run together. The session starts at step 2 of `SKILL.md` and stops before the review.
Proof: `make test` (30 tests; the 8 new ones use fake providers and run the sample projects).
Calls: 15 + 16, all with the skill at b7ed82a.
Field check to do: none.

## Existing options rule · 2026-12-20 (candidate)

Base e721afd, outside a cycle. Issue #9, the second of two pull requests; I12.
Cause: the reviewer had no rule for an avoidable service. It named the smaller option and often rated it `medium`, so the plan passed.
Change: one rule in `REVIEW_INSTRUCTIONS` (I12). Shorter wording of the neighbouring lines pays for it: the bullets about a newcomer's questions and about consequential decisions, and the research line. The bullet on length is gone, because the Size rules and the rating rule cover it. The authors' text does not change. Words the models read: 2,388 -> 2,371.
Prediction: `avoidable-service` is blocked in each of three runs; `necessary-service` and `longer-text` stay `reviewed`. One approved avoidable service or one blocked sound plan would disprove it.
Proof: `evals/check.py --only` for the three reviews: the avoidable service was blocked in three of three runs (two of six before), and both sound plans were `reviewed`. `make test`, and the family suites of Kurama, Niten and Shinobi.
Discarded on the way: two versions that also changed `plan-standard.md`. Their reviews gave the same result, but both lost the blind comparison (one `same`, one for the baseline), on public tasks only. They are not part of this change.
Calls: 33 + 22 for all versions, beyond the limit of a cycle. The owner approved the calls after the first version.
Field check to do: in the next five reviewed plans that add a dependency or service, count the blockers of this kind and those that the author disputed with success.

## Interview checks · 2026-12-21 (candidate)

Base 9cda032, outside a cycle. Issue #10, the first of two pull requests. The skill does not change here.
Cause: the kit could not show how the skill questions an owner before the first draft. Each check started from a complete request, and no check followed a conversation over several sessions.
Change: `evals/interview.py` and `evals/interview/`. Each turn is a new `claude -p` session that gets only the owner's message; the run on disk carries the rest. An owner card answers each question by topic, and a call without tools sorts the questions into topics and answers closed questions with quotes. Three cases: an invented task runner where the first answer decides the next question, and two copies of the saved run take different answers (one finishes early, one is reviewed and then corrected); a fully specified staging change; and the ordinary flow on the same task. A question outside the card is `inconclusive`, never a pass. Every turn checks the question limit, the saved open item, the owner's words in Clarifications and the project files. Words the models read: unchanged.
Baseline (the skill at 9cda032): the first interview turn asked one question but saved nothing and left the run `draft`; both branches failed the record, finish and Clarifications checks; the staging change was drafted without a question, but the reviewer asked for the interview the request named (`inconclusive`); the ordinary flow asked two questions in two turns, then one outside the card (`inconclusive`).
Calibration: three earlier runs showed flaws of the fixture, not of the skill. Both skills asked first whether a late result may publish, because the binding file says a stuck agent cannot be stopped, so the branch now starts there. The card got the topics the models asked. Astra's three review rounds found several ways for a wrong session to pass; each now has an offline test. After the measurement one check changed: an early finish may list a decision that is still open, because the summary has to, but may not ask an answered one again.
Known limits: one branching task and one routine one. The reader can place a sensible question outside the card. The ordinary flow accepts three questions spread over three turns; `question_turns` shows it. The card gained two answers after the baseline (what makes a result valid, and what the other attempt does after a publish), because the models asked for them; the baseline counts 8 requirements and later runs 10. The topic of valid results also covers tasks that were open before the change, which its answer does not settle, so the owner can repeat an answer that does not fit.
Proof: `make test` (39 tests; the 9 new ones use fake providers). A lock in `tests/test_check.py` stops parallel fakes from mixing lines in their log, which failed about one run in four before.
Calls: 37 for calibration and about 32 for the baseline, plus 7 Codex consultations for both pull requests.
Field check to do: none.

## Requirements interview · 2026-12-21 (candidate)

Base: the interview checks above, outside a cycle. Issue #10, the second of two pull requests; I13.
Cause: before the first draft the skill asks at most three questions at once and settles the rest as assumptions. An open question held nothing: the run stayed `draft`, and a review could pass it.
Change: `interview.md`, which the author reads only when the user asks for an interview, continues one or corrects its decisions. In `shogun.py`, an unchecked `- [ ]` item under Open questions, or `Interview: in progress`, makes `status`, `draft` and `review` return `needs_input` with the question. A plan reviewed before this rule keeps its review. Words the models read: 2,371 -> 2,432 on every run, plus 389 in `interview.md` when it is used. The owner allowed this growth.
Prediction: with an interview, the first question is one saved decision that holds the plan; two answers lead to two different next questions; an early finish keeps an open decision pending; a correction needs a new review; a fully specified request gets no question.
Proof: `make test` (43 tests). The four new helper tests fail on the base. The family suites of Kurama, Niten and Shinobi pass. `evals/interview.py`:

| Path | Base | Candidate |
| --- | --- | --- |
| First question | Not saved, status `draft` | One saved decision, `needs_input` |
| Two answers | No further question in either copy | Two different questions (second and third run) |
| Early finish | No open item, status `draft` | Open decision listed and pending (second and third run) |
| Review, then correction | Followed, with a new review | Followed, with a new review (first run) |
| Fully specified change | No question; the review asked for the interview | No question, `reviewed` at the first review |
| Ordinary flow | `inconclusive` after 2 questions | `inconclusive` after 2 questions |

Three runs of the candidate. In the first one it stopped after one question and settled the number of retries and the meaning of a valid result as assumptions. One sentence in `interview.md` now has the author reconsider each assumption before finishing; the second and third run used that wording and only the branching case.
In the third run the copy that keeps both attempts asked about valid results, the other attempt after a publish and the number of retries, one per session, and repeated nothing that was settled. Then it asked about tasks that were open before the change. The card repeated an answer that did not fit. The author refused it twice; the third time it checked the item, wrote the plan and asked the owner to confirm. The review then asked for deployment details, so the copy ended `inconclusive`. The review with a correction is therefore proven only with the wording before the added sentence.
Figures for the reviewed copy, base against the first run: 1 and 1 question, 3 and 4 of 8 requirements missed by the first plan, 1 and 2 revisions, 2 and 3 reviews; after the correction, 2 and 1 reviews. Third run: 5 decisions in 8 question turns, 5 of the same 8 requirements missed (5 of 10 on the fuller card), 1 review. That plan followed each answer the owner gave; the missed ones were never asked. So the interview is not shown to lower missed requirements or revisions. The fully specified change: 0 questions, 0 missed, 0 revisions, 1 review.
Known limits: one branching task, no repeated trials. An item can be checked while the author still asks the owner to confirm it; #10 stays open for that and for a review with a correction on the final wording. The ordinary flow was not shown to ask all its questions in one message. The check of the early finish changed after the second run; the third run passed the new one.
Calls: about 30 + 8 + 24, plus the consultations above.
Field check to do: in the next five interviews, count the questions, the answers that changed a later question and the assumptions the user overrode.

## Unsure owner check · 2026-12-21 (candidate)

Base 549652a, outside a cycle. Issue #10, a follow-up in two pull requests; this one changes only the eval kit.
Cause: in the last run the author closed a question that the owner had not settled, and no check aimed at that. The same run stopped on tasks from before the change and on a deployment target, which the sample project did not settle.
Change: in `evals/interview.py`, the copy that finishes early first gets a reply that leans one way but decides nothing. The question must stay open, the status `needs_input`, and no plan may appear. `operations.md` of the sample project now says how a change is installed. Words the models read: unchanged.
Known limits: the check counts open items, so it misses an author who closes the question and opens another one. The saved turns show the items.
Proof: `make test` (43 tests); one of them closes the question on the unsure reply and is caught.
Calls: none for this part; the run is in the next entry.
Field check to do: none.

## Unconfirmed decisions · 2026-12-21 (candidate)

Base: the unsure owner check above, outside a cycle. Issue #10; I13. The skill change of the follow-up.
Cause: `interview.md` told the author to ask once when a reply did not show what was decided. After asking, the author settled an open decision by inference, wrote the plan and asked the owner to confirm.
Change: an item is checked only when the user's words settle it; while a confirmation is still needed, it stays open and is asked again. Asking once now applies only to a reply that settles the decision but would not show it in Clarifications. Words the models read: 2,432 on every run, unchanged; `interview.md` 389 -> 388.
Prediction: a reply that does not settle the question leaves the same item open, with `needs_input` and no plan.
Proof: `make test`, and one run of the branching case of `evals/interview.py`. First question: ok. Early finish: ok; after the unsure reply and after the finish the same item was still open, checked in the saved turns. The copy that is reviewed and corrected ended `inconclusive` after six questions, one per session: the card has no answer to whether a replacement may start at once after a cancel request. In that copy a reply that did not fit was not taken as an answer, and the question was asked again.
Known limits: one run. The final wording has still not been through a review and a correction, so #10 stays open for that. A fixed card does not end an interview that keeps finding real decisions. Let the owner of that copy finish the interview after a few answers and accept the recommendations for the rest, instead of adding topics.
Calls: 18, and one Codex consultation for both parts.
Field check to do: none beyond the one for the interview.

## Saved interviews · 2026-12-21 (candidate)

Base af293e9, outside a cycle. Issue #10, the first of two pull requests; this one changes only the eval kit.
Cause: the correction was tested only at the end of a whole interview, and an interview can always find one more real decision that a fixed card does not answer. So the copy that is reviewed and corrected ended `inconclusive` in three of four runs. The last run also showed a defect that no check named: the author took the answer about publishing as an answer about spending, and closed that decision without asking.
Change: two cases of `evals/interview.py` that start from a saved `context.md` in a run made by the real `init`. `answer`: the owner settles one of three open decisions, and the record must keep the spending decision open. `correction`: ten decisions are settled and the plan is reviewed; then the owner changes the first one. The review must be void, the spending decision must open again, no other decision may be asked again, and the new plan must follow all that still hold. The earlier proposal, an owner who accepts every remaining recommendation, is dropped. `operations.md` of the sample project now says how agents learn a changed call, which an earlier review asked for. Words the models read: unchanged.
Known limits: the saved interviews were written for the test, after the record of the last run. They show what a session does with such a record, not that an interview writes one. A new real decision outside the card still ends a case as `inconclusive`.
Astra's review before the run found that a corrected plan could follow half of the new spending answer and pass; the reading now also asks when the first attempt is asked to stop. A plan that is not reviewed after three reviews is now `inconclusive`, and the case stops there, because the speed of the review is not what it tests.
Proof: `make test` (47 tests); the new ones close the spending decision, carry the old one into the corrected plan and ask a settled one again, and each is caught.
Calls: none for this part; the run is in the next entry.
Field check to do: none.

## What an answer settles · 2026-12-21 (candidate)

Base: the saved interviews above, outside a cycle. Issue #10; I13. The skill change of the second follow-up.
Cause: in the last run of the branching case the owner allowed both attempts to publish, and the author took that as permission for both to spend. It closed the spending decision without asking. The card held the opposite answer.
Change: two sentences in step 2 of `interview.md`: an answer settles another decision only if it rules out the alternatives; otherwise that decision stays open. Words the models read: 2,432 on every run, unchanged; `interview.md` 388 -> 405. The owner allowed the growth.
Prediction: after the answer about publishing, the spending decision is still an unchecked item. After the correction of a reviewed plan, only that decision opens again. A closed spending item, or a settled decision asked again, would disprove it.
Proof: `make test`, and one run of `answer` and `correction` of `evals/interview.py`; both ok. `answer`: the spending decision stayed open, with a recommendation that now fits the answer, and the next question was what makes a result valid. `correction`: the first plan was `reviewed` at the second review. The changed answer made the run `needs_input`. The saved turn shows the old publishing and spending decisions as superseded, the late checks as moot, spending open again, and the other seven decisions unchanged. The author also opened a decision that the change raised, when to ask the first attempt to stop; the owner's next answer settled both. The new plan was `reviewed` at its first review, followed every decision that still holds and used `takeover.log`.
Figures of `correction`: 0 questions, 0 missed requirements, 1 revision and 2 reviews before the change; 1 question, 0 revisions and 1 review after it.
Result: prediction true in one run. With the earlier runs of the branching case, each acceptance item of #10 now has a live run or an offline test.
Known limits: one run, and no run of the old wording on these cases, so the effect of the two sentences themselves is `unproven`. The saved interview says outright that its spending decision covers only the first policy; a less explicit answer may be harder to reopen. The branching case as a whole still ended `inconclusive` for the copy that is reviewed and corrected. The ordinary flow has no conclusive comparison, and fewer missed requirements are not shown.
Calls: about 14 + 3, and two Codex consultations for both pull requests.
Field check to do: in the next five interviews, count the decisions that were closed without the owner's words.

## Tool limits for the planner and the blind judge · 2026-12-23 (candidate)

Base 2dca795, outside a cycle. Issue #21, the first half of I10. No real run read.
Cause: two model calls ran without the tool limits of the review call. `draft` started `claude -p` with the user's own permissions, so an edit tool that the user's rules allow reached a call that should only plan. Under Kurama this call runs before the user approves the plan, and an edit that it makes becomes part of the starting state that Niten records. The command of the blind judge in `improve/README.md` lacked the three switches that turn delegation and the apps of the Codex account off. The event check after the call discards an answer that used a tool, but it cannot undo what the tool did.
Change: the draft call carries `--disallowedTools Edit,Write,NotebookEdit`. The planner returns its draft as text, and the helper writes the plan, so nothing that worked needs these tools. The judge command carries `--disable multi_agent_v2`, `--disable apps` and `-c agents.enabled=false`; its event check stays. Words the models read: unchanged.
Proof: `test_multi_round_handoff_and_recovery` checks the flag in every draft call, fails on 2dca795 and passes here; `make test` (47 tests); the suites of Niten (25 tests), Kagami (30) and Kurama (90, none skipped) with this Shogun.
Live, on Claude Code 2.1.357, with Claude Haiku 4.5 in empty folders: under a permission mode that accepts edits, a call without the flag wrote the file that it was asked to write, and the call with the flag wrote none and said that it had no such tool. One call with the helper's own argument list returned a reply of the draft shape. On Codex CLI 0.167.0, the judge command's new argument list ran once at effort low with a one-line prompt in place of the sheet, and its event check printed `accept`. No judgment of a comparison ran.
Known limits: the planner keeps `Bash`, so a shell command that the user's rules allow can still write. Denied tools are not reported: the second half of I10 stays open. The judge keeps a read-only shell and the MCP tools of the Codex configuration, which the event check covers after the call.
Calls: 4 small calls. The review of this change is not counted.
Field check to do: none.

## Kurama's way on from an open question · 2026-12-23 (candidate)

Base 2dca795 with the change for issue #21, outside a cycle. Issue #23, from the review of the seven projects on 2026-12-23. No real run read, and no code changed.
Cause: the README told a caller without a chat, such as Kurama, to show an open question and to continue "in a Shogun session with the answer". After such an answer a Kurama run stays paused: Kurama's engine pauses with no step to retry, its `resume --retry` then refuses, and the supported way on is `clarify ID`, which takes the answer as a new user message and starts research and a new plan. Found by reading Kurama's engine at 2b026c6 and again at d865b3f, not in a run.
Change: two sentences of the README. A standalone run after `claude -p` still continues in a Shogun session with the answer. A Kurama caller answers through the paused Kurama run with `clarify ID`. Words the models read: unchanged.
Proof: `make test` (47 tests). The two sentences were compared with `plan()`, `wait()`, `retry()` and `next_action()` of Kurama's engine.
Known limits: no run. Continuing a Kurama run across a Shogun session would be a new contract between the two, and no run has asked for it.
Correction to the entry above for issue #21, which its review asked for: the call with the flag wrote no file and replied `denied`. A separate call with the helper's argument list, with the model and effort replaced, returned structured output that passed the draft-shape check. The entry gives the first reply more words than it had.
Calls: none. The review of this change is not counted.
Field check to do: none.

## The callers in CI · 2026-12-23 (candidate)

Base 2dca795 with the changes for issues #21 and #23, outside a cycle. Issue #22 and I14, from the review of the seven projects on 2026-12-23. No real run read, and the helper is unchanged.
Cause: Shinobi, Niten, Kagami and Kurama call Shogun, and CI ran Shogun's own suite and nothing else. The Makefile had no target for the callers, which the other six projects have. The workflow started on every push and on every pull request, so a push to a pull-request branch ran it twice.
Change: `make test-callers` runs the suites of the four callers with this checkout as Shogun, each with a line per test. `make test-family` runs the own suite and then the callers. The workflow starts on a push to `main` and on a pull request. Its new job `callers` checks out Shinobi 8b58cb4, Niten dc60545, Kagami 7562bdb, Kurama 74af092 and Omokage aebb0c7 beside the candidate, installs Omokage's one package and runs the target. The job fails when a test is skipped, and when one of three tests is not reported as passed: Shinobi's `test_full_pipeline`, Niten's `test_real_shogun_handoff` and Kurama's `test_memory`, which hands a packet to `draft --memory`.
Proof: the script of the new step, run here with the five clones at exactly those commits: Shinobi 66 tests, Niten 25, Kagami 30, Kurama 92, none skipped, exit 0. The two rules on three logs: that log passes; the log without the line of Niten's handoff test fails; the log with the memory test skipped fails. `make test` (47 tests).
Known limits: the job has not run on GitHub before the pull request. The rules read the lines that the test runner prints, so they depend on that form and on the names of three tests in other projects; a pin moves only on purpose, and a renamed test then fails the job in the open. Kurama's catalogue lists no sibling for Shogun's CI, and its `check` calls that entry stale until Kurama's own pull request follows.
Calls: none. The review of this change is not counted.
Field check to do: none.

## No saved memory for the reviewer and the blind judge · 2026-12-23 (candidate)

Base 2dca795 with the changes for issues #21 to #23, outside a cycle. Issue #24 and I15, found on 2026-12-23 while reading the release notes of Codex CLI 0.180.0. No real run read.
Cause: `review`, `consult` and the blind judge inherit the user's Codex configuration. With the memory feature on, Codex puts a summary of earlier sessions into the context before the first action, and the new thread can become a source of later memories. On 2026-12-23 a read-only call on CLI 0.167.0 received such a summary of other work. No Shogun review is known to have used one.
Change: the argument list of `review` and `consult` gains `--disable memories` before `exec` and `-c memories.generate_memories=false`; the command of the blind judge in `improve/README.md` gains the same two. The README says what is kept out and what still applies. The planner's call and `draft --memory FILE` are unchanged.
Proof: `test_multi_round_handoff_and_recovery` and `test_consult_answer_is_kept_when_inputs_change` assert the switches and the absence of `--ignore-user-config`; both fail with the helper of the base. `make test` (47 tests).
The behaviour, on Codex CLI 0.145.0, 0.167.0 and 0.180.0: one turn each against a stand-in provider on this machine, with a Codex home of its own that has the memory feature on, one planted memory, one planted line of global instructions, one MCP server and web search. Three argument lists ran before and after the change: the helper's, Niten's and the blind judge's, the last one from an empty folder. The documented command of the judge equals the list that ran. On all three versions and all three lists, before: the planted memory is in the request, the thread is marked `enabled` for memory generation, and Codex also starts a memory consolidation request. After: the request is the same request without one part of 7,443 characters, the section "Memory" with the planted text; the thread is marked `disabled`; no memory job and no second request. The tools of the request, the planted instruction and the MCP server are the same before and after. With `--disable memories` alone the memory stays out and the thread stays `enabled`, so both switches are needed. With the two settings and no feature switch the memory stays out, and a memory job still starts.
Known limits: the provider was a stand-in, so no model read the request, and nothing was measured with the real provider or with a real saved memory of the user. On 0.180.0 the request names no web search tool before or after, with this stand-in; the requests differ only in the memory section there too. The judge's event check prints `discard` for the stand-in runs on 0.145.0 and 0.167.0, before and after, because the stream holds an error item about unknown model metadata; on 0.180.0 it prints `accept`. The check is unchanged. Later memory generation was not run: the proof is the mark of the thread.
Calls: none to a model. The review of this change is not counted.
Field check to do: at the next Codex CLI release that the README's minimum or the installed version moves to, repeat the stand-in turn before and after.
