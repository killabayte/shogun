[![Shogun — implementation planning with Opus and Astra](media/shogun-cover.webp)](https://killabayte.github.io/shogun/)

# Shogun

A Claude Code skill for writing implementation plans that an independent model has checked against the original task and sources. Opus owns the plan. Codex Astra investigates assumptions, challenges the draft and checks the revision. You get a Markdown file you can hand to an engineer or coding agent.

**[Explore the interactive walkthrough](https://killabayte.github.io/shogun/#walkthrough)** · [Download the offline HTML](https://github.com/killabayte/shogun/archive/refs/heads/gh-pages.zip) · [Quick start](#quick-start) · [Model settings](#model-settings) · [Design notes](REDESIGN.md)

## Quick start

Install and sign in to Claude Code and the Codex CLI. Shogun also needs Python 3.9 or later on macOS or Linux.

```sh
git clone https://github.com/killabayte/shogun.git
cd shogun
python3 install.py
```

The installer links the skill into `~/.claude/skills/shogun`. Keep the clone in place. If you only want to try it in this repository, open Claude Code in the clone and invoke the project skill directly.

In Claude Code, open the project you want to study and ask:

> /shogun Plan an export migration with Astra. Use the linked RFC, check how the existing client reads the data, and give me a way to verify compatibility before rollout.

You can also ask to “research this with Astra and write an implementation plan” in a normal conversation.

## How a plan becomes ready

```mermaid
flowchart TD
    T["Your task and sources"] --> O["Opus researches and drafts"]
    O --> A["Astra independently checks the draft"]
    A -->|Critical or major finding| O
    A -->|Missing evidence| U["A partner or the user supplies evidence"]
    U --> O
    A -->|Blocking findings resolved| H["Opus hands off the reviewed plan"]
    H -. Optional follow-up .-> B["Jira or local backlog"]
```

**Both roles can research.** Each uses the files, history, web tools and connected systems available to its own client. Opus can ask Astra for a source before the first draft. If neither can obtain a necessary fact, the skill asks which document, permission or decision would settle it and resumes the same run with your answer.

**Findings survive revisions.** An open issue keeps its ID until Astra explicitly resolves it. Critical and major findings and outstanding access requests block delivery. Opus can hand off a reviewed plan with lower-severity suggestions and offer to put them in Jira or a local backlog. Ticket creation requires your agreement.

For a concrete example, follow the [compatibility review in the walkthrough](https://killabayte.github.io/shogun/#walkthrough). A draft removes a field that an existing client still reads. The revision preserves the field and gives the executor a client-level acceptance check.

## Model settings

| Role | Default model | Default effort | Environment overrides |
| --- | --- | --- | --- |
| Author | `claude-opus-5-5` | `xhigh` | `SHOGUN_PLANNER`, `SHOGUN_PLANNER_EFFORT` |
| Reviewer | `gpt-6.2-astra` | `xhigh` | `SHOGUN_REVIEWER`, `SHOGUN_REVIEWER_EFFORT` |

You can name a different available model and supported effort in your request. Explicit choices take precedence over the environment. If the selected model is unavailable, the skill asks for access or a replacement.

## Pick up where you left off

The deliverable is **`.shogun/plans/<id>/plan.md`** in the project you studied. Give Claude the run directory to continue in a new conversation.

The same directory holds the original task, clarifications, source snapshots and review state. Both models can revisit earlier exchanges in `history/`. A change to the plan, task, shared context, model settings or registered source invalidates the previous review. For a live external document, keep a revision identifier or snapshot and refresh it when the source changes.

## Development

- Run `make test` to exercise the planner and reviewer handoffs in temporary projects with test CLIs.
- Read the [skill instructions](.claude/skills/shogun/SKILL.md) and [Python helper](.claude/skills/shogun/shogun.py) for the implementation.
- Serve the field guide locally with `python3 -m http.server 8000 --directory site`. Open `http://localhost:8000/`. All artwork, fonts and interactions ship with the static files.
- Maintainers can run `make publish-site` from the revision to publish. It updates the existing `gh-pages` branch with the committed `site/` tree and preserves the deployment history.
- To reopen a legacy Go run or verify its receipt, use [the previous CLI](https://github.com/killabayte/shogun/tree/30c04d6f4ad4600940d0b5c5227cfcd225a0334b). Its runs live separately under `.shogun/runs/`.

Shogun is released under the [MIT license](LICENSE). The site includes the [DM Sans](site/assets/fonts/dm-sans-LICENSE.txt) and [Instrument Serif](site/assets/fonts/instrument-serif-LICENSE.txt) font licenses.
