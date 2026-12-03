# Shogun in Claude Code

Design proposal, December 3, 2026. The baseline was `main` at [30c04d6](https://github.com/killabayte/shogun/tree/30c04d6f4ad4600940d0b5c5227cfcd225a0334b). This document records the intended interface, the alternatives considered and the acceptance criteria.

**Implementation update.** The project subsequently adopted a full rewrite and removed the Go CLI from the working version. The staged migration below remains part of the original proposal. For current behavior, see the [README](README.md) and [Claude Code skill](.claude/skills/shogun/SKILL.md). References to the previous implementation are pinned to its original commit.

## The conversation

> Study how configuration updates work today. Here are the RFC and the Jira discussion. Work with Astra to plan the transition. Use the old RFC for context and take requirements from this task.

The user starts in their existing Claude Code conversation. Opus reads the task, files and supporting material, writes a plan and sends it to Astra. Astra can open the sources, identify a decision that would fail and cite an omitted requirement. Opus revises the plan or responds with evidence. The two continue while there is substantive work on blocking findings. The user receives a path to the finished Markdown and a short account of the important decisions. Executing the plan takes a separate request.

An example handoff might read, “The plan is ready. Astra found that older clients would lose compatibility. Step 2 now includes a transition period and a check using an older client. One documentation improvement remains. Would you like a Jira ticket?” If the user requested a local backlog, Opus offers the same item in that format.

## Lessons from the Go version

| Observation | Design consequence |
| --- | --- |
| The default path already used one author and one reviewer. In a recorded `stats --json` run, Astra caught required fields disappearing from the output for damaged runs. [First review][first-review] | Keep independent comparison with the original requirements. The damaged-run defect is a regression case for the new workflow. |
| In a fresh workspace with both CLIs installed, the binary created a run and exited with code 2, requiring `doctor --live`. That preflight spent a control call on each model. [Certificate check][certificate] · [Live preflight][preflight] | Keep diagnostics available when investigating problems. Spend the first model call on the user's actual task and surface model errors there. |
| The fast path allowed four physical attempts and ten active minutes. Its separate two-round limit could consume a round on an internal contract failure before Astra saw a draft. [Budgets][budgets] · [Review loop][fast] | Allow further substantive revisions. Handle protocol failures and repeated disagreements separately. |
| For a two-step plan, the author returned 14 facts and five requirements. The fast path expanded the answer into research, outline and step files, then required an explicit approval and coverage checks. [Recorded draft][draft] · [Plan handling][fast] | Keep findings structured. Let the task determine the size and shape of its plan. |
| With identical recorded model answers, treating an old plan as `--input` asked the user a question. Passing it as `--reference` published after the first review. The task already gave its own requirements precedence. Private URLs could also require a manual export. [Replay cases][replays] · [Input handling][inputs] | Respect source precedence expressed in ordinary language and share accessible material when only one client can reach it. |
| Stable IDs carried findings across rounds. Publication bound approval to the actual text and recovered after interruption. Open minor findings went into the run's `review-notes.md`. [Ledger][ledger] · [Publication][publication] · [Review notes][fast] | Preserve finding identity, revision binding and recovery. Let the user decide what to do with optional findings in the conversation. |

At the time of this investigation, the previous version built on Apple Silicon with Go 1.26.3. All eight packages passed `go test -count=1 -timeout=300s ./...`, including replay tests. The local clients were Claude Code 2.1.162 and Codex CLI 0.167.0. The Codex model catalog listed `xhigh` for `gpt-6.2-astra`. An earlier project example reported `claude-opus-5-5`. Account access and latency for that pair still required a live run at that point.

## Responsibilities

**Opus leads the task.** It establishes the goal, gathers material, chooses the plan's structure, revises it and decides when to deliver. A small change may need only an outcome, a few actions and an observable check. A migration may need ordering, compatibility and rollback. A research task can end in a decision with an explicit criterion.

**Astra performs independent review.** It receives the original request, user clarifications, shared material, the actual revision and prior open findings. A useful finding identifies the affected decision, consequence, evidence and condition for closing it. Astra chooses where to investigate and can follow leads beyond the draft.

**Shogun handles the handoff.** The proposal called for a small review helper to invoke Codex with the user's available research tools, validate the response and bind it to a particular plan and input set. The earlier Codex adapter, ledger and run storage demonstrated these ideas. The visible deliverable is one plan, with sufficient local state to resume an interrupted exchange.

### Models and invocation

The proposed defaults were `claude-opus-5-5` and `gpt-6.2-astra`, both at `xhigh`. The old defaults were `claude/fable:xhigh` and `codex/gpt-6-astra:xhigh`. Allow a supported model and effort for either role. The proposed precedence was the explicit request, project settings, personal settings and built-in defaults. On failure, identify the role and model and let the user choose a replacement. [Legacy defaults][config] · [Legacy effort rules][effort]

The entry point is an installable Claude Code skill that supports ordinary language and an explicit command. When the current session's model and effort are known to match the selected author, Opus can lead in that session. Otherwise the skill gives the task, clarifications and evidence to the explicitly selected Claude planner. Keep one author through revisions. The previous `claude -p` adapter showed how to pass `--model` and `--effort` explicitly. [Claude adapter][claude]

Automatic skill invocation can retain the active session model. A frontmatter `model` field alone cannot guarantee the requested author. Distinguish effort requested by the caller from effort confirmed by the client. [Claude Code skill documentation](https://code.claude.com/docs/en/skills#frontmatter-reference)

### Research freedom

Both models choose their questions, sources, tools, depth and research order. Either can trace a dependency into a neighboring repository, inspect Git history, consult documentation or read a related discussion. This also applies to an author selected outside the current conversation.

Use the reading, search and research access granted to each client. If a necessary document is available only through Claude Code, Astra can ask Claude to retrieve the specific page or perform another search. The same applies in reverse. Share the material that can be transferred with a retrievable locator. When access is genuinely missing, identify the fact and the decision that depends on it.

The proposed skill adds no fixed cap on file reads, searches, rounds or context. User settings and model limits still apply. Preserve original locations and versions for large sources so each model can revisit the relevant sections. Surface important evidence and gaps in the plan.

The earlier author prompt suggested roughly ten file reads, while the reviewer prompt discouraged surveying the repositories. The adapters also narrowed the tool set. The proposal retained process launching and response parsing while taking research access from the client's settings. One acceptance case is a reviewer finding a related document the author omitted and citing it to challenge an assumption. [Author prompt][author-prompt] · [Reviewer prompt][reviewer-prompt] · [Claude adapter][claude] · [Codex adapter][codex]

### Sources and readiness

Links provide context by default. A direction such as “follow this specification” makes a source binding. For a private page, the client with access can preserve an excerpt and its origin. The other model can then review the same material. Missing information warrants a question when it changes the decision. The user settles conflicts between binding sources in the conversation.

| Latest review result | Author's next action |
| --- | --- |
| A critical or major finding, such as data loss, incompatibility or an infeasible step | Fix the step or supply counterevidence. Astra explicitly closes, changes the severity of or retains the same finding ID. Omission leaves it open. |
| Only medium, low or informational findings remain | Deliver if satisfied and offer a backlog. Formatting an optional item does not require another round. |
| Missing or incomplete review, or a change to the task, material source or reviewed text | Keep the draft and obtain a review of the current revision. After a failure resume the last outstanding operation. |
| A user decision is necessary, the same dispute repeats without new evidence, or an explicit user budget runs out | Return the current plan and specific blocker, then ask for the decision or offer to continue. A limit does not determine readiness. |

A valid review of the current revision must account for prior blockers and leave no blocking findings or questions. Opus makes the final delivery decision. Substantive changes require review of the changed text. Recording status and exporting optional findings can happen separately.

### Backlog

Offer Jira by default, or use a local Markdown plan or other agreed format. Each item needs a title, rationale, plan reference and acceptance criterion. The user selects which items to export. When there are none, hand over the plan.

Create Jira tickets through the configured integration only after the user agrees. Either model may read related issues during research. Persist the mapping from finding ID to ticket key and check the previous attempt after a timeout to avoid duplicates. An unavailable Jira connection leaves the reviewed plan deliverable and the proposed items available for local export.

## Original implementation sequence

| Stage | Proposed work | Acceptance example |
| --- | --- | --- |
| One request from Claude Code | Add the skill and a review operation. Carry findings, resolutions and material questions in the review response. Separate client research permissions from the old pipeline's isolation profile. Supply a single installation step. | In a clean project with authenticated CLIs, one message, one draft and one review yield a plan when there are no blockers. Test explicit model choice and starting from a different session model. |
| Revise to readiness | Store compact run state, stable findings and a digest over the plan and inputs. Handle questions and continuation in the same conversation. | Exercise a third revision, an omitted open ID, a remaining major, a medium-only review, an edited plan and interruption immediately after a successful response. Reuse recovered results. |
| Share evidence and backlog | Share the original task, an evolving source set and access to originals. Handle exports separately from plan readiness. | Exercise an outdated RFC, an inaccessible binding source, independent reviewer research, a document available through the other client, declining export and retrying an export. |
| Transition the interface | Lead the README with Claude Code. The original incremental option retained the legacy commands and deferred the retirement decision until after comparison. | Existing runs could finish in the old format. New users could obtain a plan without selecting a mode, running a manual preflight, preparing JSON or configuring Jira first. |

## Comparing the workflows

Compare a manual Claude–Codex exchange, the old `shogun plan` and the Claude Code skill on the same tasks and models. Include a small flag change, the damaged-run JSON regression, a two-source task with an outdated draft and a research task whose deliverable is a decision.

Count manual actions after installation, additional questions, calls per model and time to a usable plan. Record which errors were caught and their concrete consequences. For a simple task, aim for one user message, one draft and one review. For larger tasks, verify that an executor can use the sources, sequence and checks in the plan, and that Astra catches a known omission. Keep automation that improves the experience compared with the manual workflow.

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
