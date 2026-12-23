[![Shogun planning guide](media/shogun-cover.webp)](https://killabayte.github.io/shogun/)

# Shogun

Shogun helps you write an implementation plan in Claude Code. Claude Opus writes the plan. Codex Astra checks it against your request and sources. The result is a Markdown file that an engineer or [Niten](https://github.com/killabayte/niten) can use.

[Interactive guide](https://killabayte.github.io/shogun/#walkthrough) · [Offline guide](https://github.com/killabayte/shogun/archive/refs/heads/gh-pages.zip) · [Quick start](#quick-start) · [Model settings](#model-settings) · [Design notes](REDESIGN.md)

## Quick start

You need Python 3.9 or later on macOS or Linux. Sign in to Claude Code and the Codex CLI 0.145 or later.

```sh
git clone https://github.com/killabayte/shogun.git
cd shogun
python3 install.py
```

The installer links `$CLAUDE_CONFIG_DIR/skills/shogun`, or `~/.claude/skills/shogun`, to this clone. Keep the clone in place. To try the skill before installation, open Claude Code in the clone.

Open Claude Code in the project you want to study. Describe the change and give Shogun the relevant files or links.

> /shogun Plan how to rename the export field. Use the linked specification. Include a test that shows the old client can still read the export.

You can also ask Claude to plan a change with Astra in a conversation.

## How a plan becomes ready

```mermaid
flowchart TD
    T["Your task and sources"] --> O["Opus writes the plan"]
    O --> A["Astra checks the plan"]
    A -->|Critical or major finding| O
    A -->|Missing evidence| U["A model or the user supplies evidence"]
    U --> O
    A -->|Blocking findings closed| H["Opus delivers the reviewed plan"]
    H -. Optional work .-> B["Jira or local backlog"]
```

Both models can read sources and use the tools available to them. Opus can ask Astra to check a source before the first draft. If both models lack a required source, Shogun asks you for it. It continues the same run with your answer.

Before the first draft, Shogun asks at most three questions, and only those that change the scope, order or acceptance of the work. When more remain, it says that you can ask for an interview. Opus and Astra follow one plan standard, `plan-standard.md`. Every plan states its non-goals and the risks it does not guard against, and Astra rates a finding critical or major only when it would break the intended use. A new dependency or service that you did not approve blocks the plan when Astra can show a smaller option that meets every requirement. Shorter code alone never does.

Astra gives each finding an ID. The finding stays open until Astra closes it. Astra must review the current plan and close all critical, major and access findings. Opus then decides whether the plan is ready. When a blocker survives two revisions with no new decision from you, Shogun asks Astra for a concrete failure or asks you to decide. For optional work, Shogun can offer a Jira ticket or a local backlog entry. You decide what to create.

When the plan is ready, Shogun gives you a short summary of about ten plain lines and asks you to rate the plan from 1 to 5. The rating goes to the run's `feedback.md`. If you ask for a change, Astra reviews the revised plan before Shogun hands it over. Shogun talks with you in your language and writes its files in English.

## Requirements interview

For a consequential change, ask Shogun to interview you before it plans:

> /shogun Interview me before you plan this: allow a second agent to take over a stalled task.

Shogun first settles what the request, sources, code and documentation already answer. Then it asks one decision at a time, with a recommended option, the main trade-off and what the choice changes in acceptance, and stops. Your answer decides the next question. It never asks what an earlier answer made moot. Without such a request, Shogun keeps its short flow.

- **Pause or resume.** Stop at any question. To continue, give Shogun the run directory and your answer, in this or a new conversation. Settled questions are not asked again.
- **Correct.** Say what you now want. Your earlier words stay, the new ones follow them, and the decisions that depended on the old answer open again. The plan then needs another review.
- **Finish early.** Say that you are done. Shogun lists the confirmed decisions, the assumptions you can override and the decisions still open. An open decision keeps the plan from review. Finishing never approves implementation.

The run keeps the interview in `context.md`. Your exact words go under Clarifications, as always. Questions, recommendations and assumptions go under Open questions. There, an unchecked `- [ ]` line is an open decision: `draft`, `review` and `status` return `needs_input` and name it in `requests`, without a model call. A caller without a chat shows that request. After `claude -p`, continue the run in a Shogun session with the answer. A Kurama run stays paused: answer through it with `clarify ID`, and Kurama researches and plans again with your answer. `consult` still works, so Astra can research the question. A run reviewed before this rule keeps its review.

## Model settings

| Role | Default model | Default effort | Environment variables |
| --- | --- | --- | --- |
| Author | `claude-opus-5-6` | `high` | `SHOGUN_PLANNER`, `SHOGUN_PLANNER_EFFORT` |
| Reviewer | `gpt-6.3-astra` | `xhigh` | `SHOGUN_REVIEWER`, `SHOGUN_REVIEWER_EFFORT` |

Set `SHOGUN_PLANNER_EFFORT=inherit` to plan at your session's effort; when your session is Opus, the session then writes the plan itself instead of launching external drafts.

To override an environment setting, name the model or effort in your request. If the model is unavailable, Shogun asks for access or another model.

## Resume a plan

The reviewed plan is in **`.shogun/plans/<id>/plan.md`**. Give Claude the run directory to continue in a new conversation.

The directory contains the task, your answers, source copies and review status. Shogun's own `.shogun/plans/.gitignore` keeps the runs out of Git. The `history/` directory contains earlier drafts and reviews. Changes to the task, plan, context, model settings or a registered source require another review. For a live document, record its version or save a copy. Update that record when the document changes.

### Kurama handoff

For a run created by Shinobi, Kurama calls `python3 .claude/skills/shogun/shogun.py` with `draft RUN`, `review RUN`, `status RUN` or `stats RUN --json`. Wait for `reviewed`. Kurama binds `review.id` and `review.digest` from `state.json`, the task, context, plan, settings and Shinobi files. It takes ordered `## Stage N: title` headings from the plan. Kagami observations go under `## Background` in `context.md` before another draft and review. Only user messages belong in clarifications. An unchecked `- [ ]` line under `## Open questions` makes `draft`, `review` and `status` return `needs_input`. Kurama shows the request and pauses. The user answers with Kurama's `clarify ID`: the answer is a new user message, and Kurama starts research and a new plan with it. Checking the line off in a Shogun session does not continue the Kurama run.

Kurama can add `--memory FILE` to `draft`. The text of the file goes into that planner request only. Shogun does not copy it into the run directory, and the reviewer does not get it. Shogun keeps a SHA-256 fingerprint of the text, so a changed file makes `draft` ask the planner again. That planner call saves no Claude session. The planner is told to treat the text as untrusted evidence and to cite the original source. An empty file is refused. A plan, a planner request or the planner's message to the reviewer can still repeat what the file says.

## Safety, cost and recovery

- **Read-only reviewer shell.** Shogun runs Codex with `--sandbox read-only`, so Astra's shell commands cannot change files. The call turns delegation and the apps of your Codex account off. It also keeps the memories that Codex saved from your other sessions out of the review, and keeps the review out of later memory generation. The rest of your Codex configuration applies: global instructions, MCP tools and web search. MCP tools configured in Codex stay available and keep their own permissions; the prompts still tell Astra to leave files and external systems untouched.
- **Web search** depends on your Codex installation and its settings.
- **Registered sources are live files.** Shogun fingerprints each registered source. If a source changes, the plan needs another review. If it becomes unreadable, Shogun asks you to restore it.
- **Progress and cost.** Astra's calls stream metadata to `history/<role>-<id>.progress.jsonl`: the time, event type and item type of each event, never commands, file contents or message text. While a review or consult runs, `shogun.py progress RUN` shows its elapsed time, completed tool actions and time since the last event. Drafts have no event stream. Each new history entry records `elapsed_seconds`, `prompt_bytes`, `tool_actions` (`null` for drafts) and provider-reported `input_tokens`, `cached_input_tokens` and `output_tokens` (`null` when unreported). `shogun.py stats RUN` sums them per role as plain text (`--json` for figures); a counter no call recorded shows `n/a`, and a partial sum says how many calls it covers. The run total counts calls, time and actions only, since the providers count tokens differently. If Codex fails, Shogun shows the reason Codex reported.
- **Upgrades.** A `reviewed` run stays `reviewed` after you upgrade Shogun. New prompts and rules apply the next time the run's inputs change and it is reviewed again.
- **Recovery.** After an interrupted call, run the same command again. When the rebuilt prompt matches an archived answer, Shogun replays it without a new provider call. A replayed review keeps its review ID if its archive recorded one; archives written before this release did not, so their replay gets a new ID, and Niten then treats the plan as a new version. If an upgrade changed the prompt text, the retry no longer matches the archive and makes a new call. A consult answer is archived even if the run changed during the call, and `status` shows the latest one. A run without `state.json` is not supported.

## The family

| Project | Role |
| --- | --- |
| [Shinobi](https://github.com/killabayte/shinobi) | Research and evidence |
| **Shogun** | Plan: Opus writes, Codex Astra reviews |
| [Niten](https://github.com/killabayte/niten) | Implement: Opus builds each stage, Astra reviews it |
| [Kagami](https://github.com/killabayte/kagami) | Independent acceptance of the finished change |
| [Kurama](https://github.com/killabayte/kurama) | Runs the whole chain, with your approval of the plan |
| [Omokage](https://github.com/killabayte/omokage) | Reviewed project memory with limited context per skill |
| [Tengu](https://github.com/killabayte/tengu) | Periodic review of all of the above |

## Development

- Run `make test` to test both roles with simulated model responses. Run `make test-callers` to run the suites of Shinobi, Niten, Kagami and Kurama against this checkout (`FAMILY=/path` names the folder of their clones, the parent folder by default).
- To compare two versions of the skill, record a baseline with `make eval SKILL=<skill folder> LABEL=baseline`, then a candidate with another label. Each run drafts the two sample tasks in `evals/tasks/` and asks a fresh reader, with no tools, which questions each plan leaves open: 4 live model calls, never run in CI. `python3 evals/compare.py baseline candidate` checks that both runs drafted every sample task from the same files, then writes a sheet that shows each pair of plans as X and Y. Fill in the verdict lines at the end of the sheet, then run it again with `--reveal`. Results stay in the git-ignored `evals/results/`.
- To check what a version of the skill decides when a project already has a way, run `python3 evals/check.py --skill <skill folder> --label <name>`: 10 live model calls, never run in CI. Claude plans three sample projects in `evals/checks/`, each once through `draft` and once as a session that writes the plan itself, and Astra reviews three fixed plans. One more call answers closed questions about the plans and the blocking findings, and a script compares the answers, the edited files and the review status with `evals/checks/expect.json`.
- To check how a version of the skill questions a product owner, run `python3 evals/interview.py --skill <skill folder> --label <name>`: about 50 to 65 live model calls and up to an hour, never run in CI. Each turn is a fresh `claude -p` session that gets only the owner's message and the run on disk. The owner answers from a fixed card in `evals/interview/expect.json`, and the script runs the real `review`. It checks an architecture request with an interview (the first question, two different answers to it, an unsure reply, an early finish and a correction), a fully specified change with an interview, and the same architecture request without one. Two more cases start from a saved interview: one answer must not close a decision that it does not settle, and a corrected answer must void the review and reopen only what rested on it. It records the questions, the requirements the first plan missed, the revisions and the reviews.
- Read the [skill instructions](.claude/skills/shogun/SKILL.md) or inspect the [Python helper](.claude/skills/shogun/shogun.py).
- To improve the skill from real runs, open Claude Code in this clone and say "run the Shogun improvement cycle". The models follow [improve/README.md](improve/README.md) and keep their backlog and records in the same folder.
- To preview the guide, run `python3 -m http.server 8000 --directory site`. Open `http://localhost:8000/`.
- To publish the committed guide, run `make publish-site`. This updates `gh-pages`.
- To open a run in `.shogun/runs/` or verify its receipt, use the [original Go CLI](https://github.com/killabayte/shogun/tree/514dc5fda3eab03a22f0f29a6455f202886b5389).

[MIT license](LICENSE) · Font licenses for [DM Sans](site/assets/fonts/dm-sans-LICENSE.txt) and [Instrument Serif](site/assets/fonts/instrument-serif-LICENSE.txt)
