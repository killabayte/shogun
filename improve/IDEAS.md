# Ideas

One entry per idea. Status is `open`, `accepted N` (merged in cycle N), `rejected N` with the condition that reopens it, or `watch`. Code references are for commit d0cbbb5.

Two independent reviews (Fable 5.2 and Astra 6.2, 2026-12-06) produced I1 to I10; see `research/cycle-0/`. They are ranked by value to the user. The suggested order of work is different: I2 first (small, and it closes a privacy gap), then I5 and I6 (they make wording changes measurable and feed the cycle), then I1, I3 and I4 through blind comparisons, then I7 to I10 with tests only.

## I1. An assumption never waives a requirement (open)

- **Problem.** The standard lets the author settle open questions as assumptions (`plan-standard.md:14`, `:18`; `SKILL.md:22`), but no rule says what an assumption may not do. The Go version had that rule after two real runs in which an assumption made an exception to the task and the reviewer approved it (commit 103177c). The rule was lost in the move to a skill.
- **Change.** Two sentences in `plan-standard.md`: an assumption settles only what the task and the binding sources leave open; it never weakens a requirement or makes an exception to one. When binding sources conflict and the user set no precedence, ask which governs.
- **Check.** A task that requires JSON output for every input, including an empty one. The reviewer rejects a plan whose assumption exempts empty input, and accepts one that assumes an unspecified indentation.
- **Cost.** 1 to 2 hours. Low risk.

## I2. Keep private runs out of the host project's Git (accepted, release 1.0.0)

- **Problem.** Runs hold the task, context, source links and reviews. This repository ignores `.shogun/` only for itself (`.gitignore:1`). In another project nothing stops `git add -A` from staging a run (`shogun.py:194-198`). Both reviewers found it; one reproduced it in a new repository.
- **Change.** On every `init`, make sure `.shogun/plans/.gitignore` exists and ends with a `*` line, keeping any other lines, so projects that already have runs are covered too. Shogun owns that folder, so the change does not depend on any ignore file the project keeps. Check that Niten reads the run folder from disk; if it needs a tracked plan, the user copies the reviewed plan elsewhere (`SKILL.md` step 5 already allows that).
- **Check.** In a new Git repository, in one that already has an untracked run, in one whose `.shogun/.gitignore` ignores something else, and in one whose `.shogun/plans/.gitignore` has only another rule, `git add --dry-run .` after `init` lists an ordinary project file and nothing under `.shogun/plans/`.
- **Cost.** 1 to 2 hours. Low risk.
- **Done.** `init` makes sure the file ends with a `*` line and keeps the project's other lines. Niten's N6 went first.

## I3. Give the author the reviewer's rules, and require a check that proves each stage (open)

- **Problem.** Some rules exist only in the reviewer prompt: trace every binding requirement to a check, and move scope expansion to a "Later" list (`shogun.py:69`, `:73-76`). The author never sees them, so a first draft can earn a major finding for a rule it was not given. The standard's own example ends with `make test`, a check that passes before the change too (`plan-standard.md:56`). Nothing asks that the files, commands and versions a plan names exist.
- **Change.** In `plan-standard.md`, which both roles read: give every binding requirement at least one check; in each stage, at least one check fails before the stage and passes after it; put ideas beyond the request under `## Later`; name files, symbols, commands and versions as they exist today and mark what the plan creates as new. Shorten the matching reviewer bullets so that the word count does not grow.
- **Check.** Blind comparison. Once I5 exists, fewer blockers at the first review.
- **Cost.** 1 to 2 hours and one comparison. Risk: longer plans; the Size rules and the blind verdict guard against it.

## I4. Make every blocker say what fails and what closes it, and close it where the executor can find the decision (open)

- **Problem.** The design promises a closing condition for each finding (`REDESIGN.md:29`). The prompt asks only that detail "suggest how to settle it" (`shogun.py:61-62`). The concrete failing scenario is requested only after two failed revisions (`SKILL.md:41`). And a blocker can close on a rebuttal in the author's message while `plan.md` stays unchanged (`tests/test_shogun.py:243`): the executor never sees that decision.
- **Change.** In `REVIEW_INSTRUCTIONS`: a critical or major finding has three labelled parts, `Fails when:` (inputs, steps, wrong result), `Evidence:` and `Closes when:` (the observable change). Before closing a blocker, the reviewer names where the executor finds the decision: a passage in the plan or a precise locator in a named source. A justified rebuttal of a false alarm still closes it. In `SKILL.md` step 4: make `Closes when` true, or dispute `Fails when` with evidence. No schema change.
- **Check.** One assertion in the handoff test. With I5, reviews per run and stuck blockers fall, and the planted conflict is still caught.
- **Cost.** 2 hours. Low risk: findings get longer.

## I5. Let the eval kit measure what ships (open)

- **Problem.** The kit drafts and asks a fresh reader (`evals/run.py:99-112`). It never runs `review`, so a change that makes Astra approve everything scores like the baseline. Neither sample task has a binding source that conflicts with the request, although that is the README's own example. Measurement is also biased: the kit drafts at `xhigh` while the product default is `high` (`evals/run.py:23`, `shogun.py:20`); child `claude -p` calls load the operator's `CLAUDE.md`, skills, hooks and MCP servers; the reader gets the task and the plan but not the sources the plan names (`evals/run.py:66`), although the core test gives the newcomer those sources; and the blind sheet prints each plan's question count (`evals/compare.py:67-68`).
- **Change.** Two pull requests. (a) A fixed reviewer check: one flawed plan and its sound twin for the same sources, sent through the real `review` command; the flawed plan must get `revise` with the expected finding and the sound one `reviewed`. It stays, because a reviewer that approves everything passes whenever the author gets the first draft right. Add a sample task with a planted conflict (rename an export field while a supported old client still reads it) and a `--review` mode that loops `review` and `draft` for at most three reviews and records where the conflict was caught. Keep what a plan must name outside the task folder, for example in `evals/expect/`: the runner copies the whole task folder to the drafter. (b) Draft with the skill's own defaults and record them; set `CLAUDE_CODE_SAFE_MODE=1` for child calls; append the named sample-task files to the reader's input; print question counts only with `--reveal`. Start a new baseline after each.
- **Check.** Offline tests with fake providers. One live baseline shows where the conflict is caught today.
- **Cost.** 6 to 9 hours and about 10 live calls to calibrate the task.
- **Done so far** (existing options checks, issue #9). `evals/check.py` sends one flawed plan and two sound ones through the real `review`, keeps the expected results in `evals/checks/expect.json` and runs its Claude calls in safe mode. Still open: the planted conflict, the loop of `review` and `draft`, and all of (b) for `evals/run.py`.

## I6. Make each run a record that can serve as evidence (open)

- **Problem.** History entries hold no skill version and no time (`shogun.py:840-847`), so a rating cannot be tied to the text that produced the plan. Nothing lists runs across projects. `feedback.md` has no fixed lines, and the rating comes before anyone has carried out the plan.
- **Change.** Add `skill` (12 hex digits of a SHA-256 over the skill files) and a UTC time to every history entry. At `init`, append the run path to `~/.shogun/runs.log`, best effort. The index only helps to find runs; a cycle still reads only the projects the owner selects. In `SKILL.md`: `feedback.md` starts with `Rating: N/5` and `Raise by one: ...`; when the user returns to a delivered run, ask once how it went and add `Outcome: as written | with changes | not carried out`.
- **Check.** One test: the entry has `skill` and a time, and the index has the path.
- **Cost.** 3 hours, as two pull requests (helper, then `SKILL.md`).

## I7. Keep a review the user paid for, and show a failed call as failed (open)

- **Problem.** If the plan, the context or a source changes while a review runs, the answer is discarded before it is archived (`shogun.py:853-858`); `stats` then shows no call. The skill invites this: reviews run in the background and every user remark goes into `context.md`. Separately, after a provider failure `progress` keeps counting up as `running_or_failed`, because no terminal event is written (`shogun.py:537-540`, `:606-608`).
- **Change.** For `review`, archive the answer against the digest it was given and return `draft` with `stale_inputs: true`; keep the findings so the next review continues their IDs. On a nonzero provider exit, append a metadata-only `attempt.failed` event, and report `failed` with a fixed elapsed time.
- **Check.** The test that pins today's behaviour (`tests/test_shogun.py:276-278`) expects one archive and one call. The fake-provider failure test polls twice and sees the same duration.
- **Cost.** 2 to 4 hours. Low risk.

## I8. A consult request blocks readiness until it is answered (open)

- **Problem.** From a reviewed plan, `consult` can return `needs_input`, and the next `status` still says `reviewed` (`shogun.py:707-720`, `:754`, `:812`). After an interruption the unanswered request is easy to miss.
- **Change.** Reserve consult `requests` for missing evidence that changes a named decision or check. Carry each one into the access-finding ledger until a fresh review resolves it.
- **Check.** Interrupt after the consult, run an unrelated second consult, then supply the evidence: the first two keep `needs_input`; the last allows `reviewed` again.
- **Cost.** 4 to 6 hours. Medium risk: readiness and replay are involved.

## I9. Tell the user when a run does not converge (open)

- **Problem.** `stuck` follows one finding ID (`shogun.py:344-359`, `:728`). A blocker that returns under a new ID starts again at 1, and the reviewer is told to open a new ID whenever the level changes (`shogun.py:63-64`). A run where each revision earns a different blocker is never flagged.
- **Change.** Count reviews in a row that end with a critical or major finding; reset on a clean review or a new user decision. From the fourth, `status` returns `rounds: N`, and `SKILL.md` asks the user, with `stats`, whether to continue, narrow the scope or accept the risk.
- **Check.** Six reviews with the same objection under new IDs show `rounds: 4` at the fourth, and nothing after a new clarification.
- **Cost.** 1 to 2 hours. The threshold is one constant.

## I10. Give the external planner no edit tools, and report what it was denied (first half accepted, issue #21; the report open)

- **Problem.** Astra runs read-only (`shogun.py:554`). The planner runs `claude -p` with the user's own permissions (`shogun.py:566-568`), so allowed edit tools reach a call that should only plan. In the other direction, denied tools such as web fetches fail silently: the result's `permission_denials` field is ignored (`shogun.py:571-583`).
- **Change.** Add `--disallowedTools Edit,Write,NotebookEdit` to the draft call. Return the names and counts of denied tools as `denied_tools`, without their inputs. `SKILL.md`: fetch that material in the session, or tell the user which permission to allow.
- **Check.** The fake `claude` test asserts the flag and the returned names. Confirm once with a live draft.
- **Cost.** 2 hours.

## Smaller ideas

- open: a progress stream for drafts (`--output-format stream-json`).
- open: `SHOGUN_PLANNER=inherit`, so that a session on another model writes the plan itself. Decide from the share of runs with external drafts.
- open: a `list` command for resuming.
- open: CI on Python 3.9, the minimum the README promises (`.github/workflows/ci.yml`). First data, 2026-12-19: `make test` passed on Python 3.9.6.
- open: a held-out sample task, `h1`, invented, in another domain (for example an operations change with an ordering constraint). Until it exists, a wording change is compared on the public tasks only.
- open: prove `SKILL.md` steps in a live session on the candidate: start in an empty folder with `claude --add-dir <worktree>` and call the candidate by its prefixed name, because `/shogun` runs the installed skill. Not tried yet.
- open: after an explicit planner asks for input and the session becomes the author, `review` returns the old request until `draft` runs.
- open: review small plans at `high`. Check with I5's review mode that the planted conflict is still caught.
- done (Codex 0.178 follow-up): `TOOL_ITEMS` is checked against Codex 0.179.0 and keeps its five types. `tool_call`, new in 0.178, stays out: a model in Code Mode sends one for each `exec` cell, and the commands of a cell are counted already. A wait (`sleep`) or an image view (`view_image`) has no other item and is not counted. Check the list again when the Codex stream gains an item type.
- watch: `--bare` may become the default for `claude -p`, and it does not use the subscription login. Drafts and the eval kit would then need an explicit mode.
- rejected 0: the fresh reader as a gate inside the product. It would turn the kit's independent measure into a target. Reopen when the kit has a second measure.

## I11. Document the Kurama handoff (accepted, Kurama follow-up)

Name the public commands, review fields and editable Background section together. Keep the existing plan format. A change to these inputs needs Kurama’s family test.

## I12. Justify new work against what the project already has (accepted, existing options rule)

- **Problem.** Issue #9. `plan-standard.md` asks for rejected alternatives, but not for a look at the commands and settings that exist. The reviewer has no rule for an avoidable service. It finds the smaller option, but often rates it `medium`. Then the plan is `reviewed`, and the executor builds a service that the team must run.
- **Evidence.** The new `evals/check.py` against the skill at b7ed82a. A plan whose one serious flaw is an avoidable service was blocked in two of six runs. The authors already did well: all plans used the existing option, edited only what the request needs and named what a near match misses.
- **Change.** One rule in `REVIEW_INSTRUCTIONS`: an unapproved dependency or service is scope expansion when the reviewer shows a smaller option that meets every requirement and names the burden it avoids. Shorter code alone is low at most. `plan-standard.md` stays as it is.
- **Check.** The flawed plan gets `revise` in each of three runs, and the two sound plans stay `reviewed`.
- **Tried and left out.** The same idea as a rule for the author in `plan-standard.md`, in two versions. Both kept all six plans right, as they were before, and both lost the blind comparison on the workshop task. The first one also removed the example of a small plan, and the plan for the code task grew by 40 percent. Keep that example. Both versions met the same baseline plan, so chance is possible. Reopen when a plan builds what the project already has.

## I13. Ask an owner one decision at a time, and hold the plan while one is open (accepted, requirements interview)

- **Problem.** Issue #10. Three questions in one message cannot follow from each other, and a decision left open did not stop a review.
- **Evidence.** `evals/interview.py` against the skill at 9cda032: an interview request saved no question, and the run stayed `draft`.
- **Change.** `interview.md`, read only on request, and a gate in `shogun.py` for unchecked items under Open questions.
- **Check.** Different answers lead to different next questions, an open decision keeps the plan at `needs_input`, and a fully specified request gets no question.
- **Still open.** An interview was not shown to lower the requirements that the first plan misses. The sentence about what an answer settles has no baseline run. Both need more than one run of each version.

## I14. Run the callers in CI (accepted, issue #22)

- **Problem.** Issue #22. Shinobi, Niten, Kagami and Kurama call Shogun, and Shogun's CI ran only its own suite. A change to a seeded heading or to the registration of sources could pass here and break Shinobi's handoff, and the break would show at the next release check by hand. Each push to a pull-request branch also ran the workflow twice.
- **Change.** `make test-callers` runs the four suites with this checkout as Shogun. A second CI job, `callers`, checks out the four callers and Omokage at pinned commits beside the candidate and runs that target. It fails when a test is skipped, and when the handoff tests of Shinobi and Niten or Kurama's test of `draft --memory` are not reported as passed. The workflow starts on a push to `main` and on a pull request, like the other six projects.
- **Follows.** Kurama's catalogue lists the siblings that each CI tests against. Shogun's entry there changes in a pull request of Kurama's own, after this one.

## I15. Keep Codex's saved memories out of the reviewer and the blind judge (accepted, issue #24)

- **Problem.** Issue #24. The reviewer's call keeps the user's Codex configuration, on purpose, for MCP tools and web search. With the memory feature on, Codex puts a summary of other sessions into the context before the reviewer's first action, and the new thread can later feed memory generation. An independent review and a blind judge then start with what Codex remembers of other work, and an empty working folder does not prevent it.
- **Change.** `review` and `consult` pass `--disable memories` and `-c memories.generate_memories=false`, and so does the documented command of the blind judge. The first keeps the saved memory out of the call. The second keeps the thread out of later memory generation: with the feature switch alone the thread stays marked as a source. The user's configuration still applies; there is no `--ignore-user-config`.
- **Limits.** This covers Codex's automatic saved memories. Global instructions, files that the reviewer can read and MCP tools are as before. It erases no session history and no existing memory. The planner's `draft --memory FILE` is unchanged.
- **Check.** The two argument tests. For a new Codex CLI release: one turn against a local stand-in provider with a Codex home of its own that holds a planted memory, before and after the switches; compare the two requests and read how the thread is marked.
