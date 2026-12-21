---
name: shogun
description: Creates deeply researched implementation plans in Claude Code with independent Codex Astra review. Use for Shogun, “plan with Astra”, “research this and build a plan with Codex”, or when the user asks Claude and Codex to research and refine a plan together.
effort: xhigh
---

# Shogun

Own the plan as its author. The reviewer is an independent research partner. Choose the scope, sources, depth and structure to fit the task. Plan implementation; actually implementing it is a separate request.

Use the bundled helper via `python3 "${CLAUDE_SKILL_DIR}/shogun.py"`. If the client displays this placeholder literally, resolve `shogun.py` next to this SKILL.md using the skill's reported base directory. Run from the user's project.

- Run `draft`, `review` and `consult` as background commands and wait for them to finish; a long call can outlast a foreground tool timeout.
- During a `review` or `consult`, `progress RUN` reports Astra's elapsed time, tool actions and time since the last event. Pass it on during long calls, e.g. "Astra: 12 min, 9 actions, last activity 40 s ago". A `draft` has no progress stream.
- `stats RUN` answers what a run cost: calls, time, actions and tokens per role.
- **Language.** Talk to the user in their language. Everything Shogun stores is in English. Store the user's words as exact English translations marked "(Translated from <language> by the author.)". Use another file language only when the user asks, and record that choice in `context.md`.

1. **Start or continue.**
   - New task: call `init` with the original request on stdin, as data. Keep its meaning intact. If it is not in English, pass an exact, marked English translation. Honor explicit choices with `--planner`, `--planner-effort`, `--reviewer`, `--reviewer-effort`. `--planner-effort inherit` (or `SHOGUN_PLANNER_EFFORT=inherit`) pins this session's effort at `init`.
   - Continuation: reuse the run path and call `status RUN`. Apply any model or effort change the user asks for in `RUN/settings.json` before choosing the author.
   - `init` seeds `RUN/context.md` with headings. Fill them with the binding sources, relevant earlier conversation, attachments and decisions, and the user's exact clarifications.
   - Before the first draft, look in the supplied material first. Then ask at most three questions, in one message, and only those that change scope, order or acceptance. Record each choice still open that does so under Open questions as `- [ ] <question>`, which holds the plan until you check it, and the answers under Clarifications. If more than three remain, say the user can ask for an interview. Settle only reversible details as marked assumptions the user can override.
   - **Interview.** When the user asks to be interviewed first, `context.md` says `Interview: in progress`, or the user changes a decision of a finished interview, follow `interview.md` next to this file instead of the bullet above.
2. **Research freely.**
   - Both roles can use repositories, history, documentation, web search and connected systems with their existing access. Give both the primary sources, locators, versions and evidence.
   - Pass known local sources to `init --source FILE` (repeatable). Register later decision-critical files with `source RUN FILE [FILE ...]`, so a change invalidates their review. Use `RUN/sources/` for snapshots or exports. Preserve which sources the user considers binding.
   - For a source only one client can reach, fetch it there and share the authorized material or a retrievable locator.
   - To have Astra look something up, call `consult RUN` with the question on stdin, even before a draft. Put the evidence and its archive path in context.
   - When a document, permission, dataset, tool or decision seems missing, try the available paths, then ask the user for the smallest concrete addition and explain which decision it affects. Save the question under Open questions as an item, pause, and continue the same run with the answer. Never ask for credential values.
3. **Write the draft.**
   - Read `plan-standard.md` next to this file and follow it when writing `RUN/plan.md`. The `draft` and `review` commands include the standard automatically.
   - Find this turn's effort, in this order: the value `echo $CLAUDE_EFFORT` prints; if empty, `CLAUDE_CODE_EFFORT_LEVEL` when set; if not, this skill's frontmatter effort on the turn that invoked it, or the effort the user selected on a later turn. Record the result in context.
   - Compare with the planner and `planner_effort` in `RUN/settings.json`. When both the model and the effort match, write the plan yourself. When either is a known mismatch, call `draft RUN`. When the model matches and the effort is unknown, write it yourself, record the assumed effort, and tell the user once.
   - Keep the same author across revisions. If the selected model or login is unavailable, show the error, ask for access or a replacement, and apply the choice in `RUN/settings.json`. A new author first examines or revises the existing draft.
4. **Exchange evidence and refine.**
   - Call `review RUN`. Read the full feedback and all open findings. `RUN/history/` holds earlier exchanges and drafts.
   - Register any newly cited decision-critical local source.
   - For `revise`, revise the plan or answer by finding ID under "Author's responses to findings" in context.
   - For `needs_input`, get what is missing with either partner's tools or from the user, record it in context, and rerun that role. For requests from the explicit planner, call `draft` again first.
   - Record every answer, amendment or decision the user gives under Clarifications, as exact lines, each prefixed with `> `, even with fuller notes elsewhere. That includes unsolicited changes. Shogun uses that section to tell a new requirement from a repeated blocker.
   - Repeat while material questions or critical or major issues remain. When a dispute needs the user, show the alternatives and their consequences.
   - When the result lists `stuck`, those blockers survived two revisions with no new user decision. Before revising them again, take one step per ID. If the point needs a choice only the user can make, ask the user. Otherwise, whether you dispute it or agree but your fixes have not closed it, run `consult RUN` and ask Astra for the concrete failing scenario: the inputs, the steps and the wrong result. Record the answer under Author's responses, then revise. If an ID is still listed at the next review after its consult, ask the user. Ask in plain words: "Astra still objects after two revisions:", then one line per option saying what it changes, ending with "Which do you choose?"
   - After an interruption, check `status RUN` and retry the pending operation. A provider error leaves the work pending.
5. **Deliver.**
   - Call `status RUN` on the final files. Only a current `reviewed` status and a satisfied author mean the plan is ready.
   - Show a card of about 10 lines in the user's language, in plain words: the outcome, decisions that need sign-off, the number of stages, open optional findings, and the next action. The next action is the Niten command for a Git-backed implementation plan, otherwise the owner's first step. Use no internal labels such as decision numbers, finding IDs or codes, and no unexplained terms. Point to `plan.md` for details.
   - Ask the user to rate the plan from 1 to 5, and to name the one change that would raise it a point. Put the rating and comments in `RUN/feedback.md`. A requested change goes into context under Clarifications. Revise the same run, review it again, and offer the handoff only once it is `reviewed` again.
   - If requested, copy the exact reviewed bytes elsewhere. Optional findings can be fixed now with another review, or deferred.
   - Offer Jira by default for deferred findings, or a local backlog. Each item carries the run and finding ID, the rationale, the plan reference and an acceptance criterion. Create tickets only when the user agrees. Keep returned keys in `RUN/backlog.md`. Before a retry, check those keys and search Jira for the run and finding ID. Exporting is separate from readiness.
