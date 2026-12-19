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
