# Why Shogun became a Claude Code skill

This design record describes the proposal of December 3, 2026. It compares the skill with [the Go CLI at the time](https://github.com/killabayte/shogun/tree/30c04d6f4ad4600940d0b5c5227cfcd225a0334b). The team considered a gradual migration and later replaced the Go CLI. See the [README](README.md) for current commands and settings.

## What the user needs

A user should be able to start in an existing Claude Code conversation.

> Plan the configuration change with Astra. Use the Jira discussion for requirements. Use the old specification for background.

Opus writes the plan. Astra checks the sources and identifies anything the plan missed. For example, an old client might still need a field that the plan removes. Opus can keep the field during the change and add a test with that client. The user gets the reviewed Markdown file and a summary of the decisions. Implementation starts with a separate request.

## What we learned from the Go CLI

| What happened | Design decision |
| --- | --- |
| Astra found missing fields in `stats --json` for damaged runs. [Recorded review][first-review] | Keep an independent reviewer. Check the plan against the original requirements. |
| A new run exited with code 2 until the user ran `doctor --live`. This check called both models. [Startup check][certificate] · [Model checks][preflight] | Use the first model call for the task. Report access errors when they occur. |
| The CLI allowed four attempts, ten active minutes and two review rounds. An internal error could use a round before Astra saw the draft. [Limits][budgets] · [Review loop][fast] | Let the models continue when another review can resolve a problem. Handle failed calls separately. |
| For a two-step plan, the author returned 14 facts and five requirements. The CLI created several files and required another approval. [Recorded draft][draft] · [Plan files][fast] | Let the task determine how much detail the plan needs. |
| The same old plan produced different results with `--input` and `--reference`. A private link could require a manual export. [Replay tests][replays] · [Inputs][inputs] | Let users say which sources set requirements. Share a source through the client that can read it. |
| Findings kept their IDs between reviews. Approval applied to a specific plan. The CLI could recover after an interruption. [Finding records][ledger] · [Recovery][publication] · [Review notes][fast] | Keep the IDs and review history. Let the user choose which optional findings to save. |

The old version passed tests in eight Go packages on Apple Silicon with Go 1.26.3. The test command was `go test -count=1 -timeout=300s ./...`. The clients were Claude Code 2.1.162 and Codex CLI 0.167.0. The Codex catalog listed `xhigh` for Astra. An earlier example named Opus. A live test was still needed to check access and response time for both models.

## Who does what

- **Opus writes the plan.** A small change can have a few steps and one test. A migration can require a sequence, compatibility checks and a rollback procedure.
- **Astra checks the plan.** Each finding identifies the affected decision, the evidence, the consequence and the condition for closing it.
- **The helper records the review.** It sends the task and current plan to Codex. It checks the response and saves enough information to resume the run.
- **The user makes decisions.** If sources give conflicting requirements, the models explain the conflict. The user decides which requirement applies.

### Model selection

The proposed defaults were `claude-opus-5-5` and `gpt-6.2-astra`, both at `xhigh`. The old CLI used `claude/fable:xhigh` and `codex/gpt-6-astra:xhigh`. The proposal gave the user's request priority over project settings, personal settings and built-in defaults. See the [current settings](README.md#model-settings) for the implemented order. [Old model settings][config] · [Old effort settings][effort]

The current Claude session can write the plan when its model and effort match the user's selection. Otherwise, the helper calls the selected author with `--model` and `--effort`. A skill can inherit the active session model. The design therefore checks which author will write the plan. If a model is unavailable, the user chooses a replacement. [Claude adapter][claude] · [Claude Code skill settings](https://code.claude.com/docs/en/skills#frontmatter-reference)

### Sources and access

The old author prompt suggested about ten file reads. The reviewer prompt discouraged broad searches. The adapters also restricted the available tools. [Author prompt][author-prompt] · [Reviewer prompt][reviewer-prompt] · [Codex adapter][codex]

In the proposed skill, each model can use its client's tools, including history, nearby repositories and linked documents. Both can follow a source the other model missed. The skill adds no fixed limit on searches or review rounds. Client and model limits still apply.

The user can identify a source as a requirement. Other links provide context. For a private document, the model with access can share an authorized excerpt and its source location. The plan records the versions that matter. If a missing fact affects a decision, the user gets a specific question.

### Review decisions

| Review result | Next action |
| --- | --- |
| A critical or major finding remains open | Opus revises the plan or gives contrary evidence. Astra updates the finding under the same ID. Omitting it leaves it open. |
| Only medium, low or informational findings remain | Opus can deliver the plan once satisfied with the current review. The user can defer optional work. |
| A review fails, or the plan or inputs change | Keep the draft. Review the current version. After an interruption, resume the pending operation. |
| A dispute needs a user decision, or the user's budget runs out | Show the current plan. Explain what prevents delivery and ask how to continue. |

For a backlog item, record its title, reason, plan reference and acceptance criterion. Offer Jira or the user's chosen format. Create a ticket only with permission. Save its key with the finding ID. Before retrying, check for an existing ticket. If Jira is unavailable, offer a local file. The reviewed plan can still be delivered.

## Proposed tests and migration

The original proposal had four stages. These were acceptance tests for the design.

1. **Start from one request.** Test a simple task with one draft and one review. Test a user-selected author when the session uses another model.
2. **Resume a review.** Test a third revision, an omitted finding ID, an open major finding and a review with only medium findings. Test a changed plan and an interruption after a successful response.
3. **Share evidence and optional work.** Test an old specification, a missing required source and a source available to only one model. Test a reviewer finding that source independently. Test declining a backlog entry and retrying an export.
4. **Compare the interfaces.** The gradual option kept the old commands so users could finish old runs. The new interface had to work without a mode selection, a manual startup check, JSON input or Jira setup.

The proposed comparison used the same tasks and models for manual review, the Go CLI and the skill. Cases included a flag change, damaged JSON output, an outdated draft and a research decision. The measures were user actions, extra questions, model calls, time to a usable plan and errors found. For a large task, the final check was whether an engineer could implement and test the change from the plan.

[first-review]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/cmd/shogun/testdata/live-2026-09-28-stats-json/0002-plan-reviewer.json
[certificate]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/cmd/shogun/pipeline.go
[preflight]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/provider/preflight.go
[budgets]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/cmd/shogun/plan.go
[fast]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/pipeline/fast.go
[draft]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/cmd/shogun/testdata/live-2026-09-28-stats-json-input/0001-plan-planner.json
[replays]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/cmd/shogun/replay_test.go
[inputs]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/inputs/inputs.go
[ledger]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/pipeline/ledger.go
[publication]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/pipeline/integrate.go
[config]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/config/config.go
[effort]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/config/modelspec.go
[claude]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/provider/claude.go
[codex]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/provider/codex.go
[author-prompt]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/pipeline/prompts/plan.planner.tmpl
[reviewer-prompt]: https://github.com/killabayte/shogun/blob/30c04d6f4ad4600940d0b5c5227cfcd225a0334b/internal/pipeline/prompts/plan.reviewer.tmpl
