# Shogun: expert brief, round 1 (independent review + self-improvement design)

## Context

Shogun is the owner's open-source Claude Code skill: https://github.com/killabayte/shogun.
The experts read a clean clone of `main` (commit 43790f5).
Shogun turns a request into a reviewed implementation plan. Claude Opus writes the plan, Codex Astra
reviews it until no critical, major or access finding stays open. Then the user gets a short card
and rates the plan from 1 to 5 in `RUN/feedback.md`.

Read all of these before you start:
- `README.md`, `REDESIGN.md`
- `.claude/skills/shogun/SKILL.md`, `plan-standard.md`, `shogun.py` (about 930 lines)
- `evals/` (run.py, compare.py, fresh-reader.md, tasks/), `tests/`, `Makefile`, `.github/workflows/ci.yml`, `install.py`
- `git log` (116 commits). The branches `improve/1-...` to `improve/5-...`, `one-page-plans`, `stats`,
  `inherit-effort` and `stuck-blockers` show how the owner improved the skill so far: one change per
  pull request, each reviewed. `make test` passes (21 tests, Python 3.9).

The owner's request (translated from Russian): "Go through this project with Fable 5.2 MAX and
Astra 6.2 MAX. I want 5-10 improvements for this project. Also a folder and a design for the models
that describes a strategy for self-improvement of the skill, which we will run from time to time."
The owner prefers designs that are simple but very effective.

## Your task

Work alone. Do not read other experts' output. Do not change any file in the repository. You may use
the web and documentation for current facts about Claude Code skills, `claude -p`, and the Codex
CLI; cite what you rely on with a link or a `file:line`.

### Part A: 5 to 10 improvements

Rank them by value to the user of the skill: plan quality first, then the user's time and cost,
then maintainability. For each improvement give:
- **Problem:** what goes wrong today, with evidence (`file:line`, a quote, or a reproducible scenario).
- **Change:** the smallest change that fixes it, concrete enough to become one pull request.
- **Effect and check:** how anyone can tell it worked (a test, an eval comparison, an observable result).
- **Cost:** rough size (hours) and risk.

Prefer real defects and gaps in plan quality over polish. Say plainly if something works well and
should stay as it is. No more than 10 items; fewer strong items beat many weak ones.

### Part B: a self-improvement strategy the models can run from time to time

Design a folder in the repository (you choose the name and place) that a model reads when the owner
says, for example, "run the Shogun improvement cycle". It should let a Claude Code session, with Astra
as an independent checker, improve the skill safely and repeatably. Cover:
1. **Signals.** What evidence a cycle uses: user ratings and the "one change that would raise it a point"
   in `feedback.md`, `stats`, stuck blockers, findings that survived revisions, eval fresh-reader
   questions, the owner's notes, failures. Where each lives today (runs are under `.shogun/plans/` inside
   *other* projects, so they are scattered) and the smallest way to collect them.
2. **The cycle.** Steps from evidence to a merged change: diagnose, pick one change, write the
   candidate, evaluate it against the baseline (the existing `evals/` blind comparison or better),
   promote or discard, record the result. Who decides what (the owner keeps the final say on merging).
3. **Guardrails.** Against overfitting to the two sample tasks, against optimising the fresh-reader
   question count (Goodhart), against drift from the plan standard's core test, against cost runaway,
   and against leaking private content from users' runs into the public repository.
4. **Memory between cycles.** What the folder keeps (a ledger of cycles, hypotheses tried, accepted and
   rejected changes, open ideas) so the next cycle does not repeat a rejected idea.
5. **Cadence and cost.** When to run a cycle, the stop rules, and a rough cost per cycle in model calls.
6. **The folder layout.** A file tree with one line per file. Then a full draft of the main
   model-facing document (the one a model reads first), at most about 1,500 words, in plain English,
   in the style of the repository's README.

## Output

Write your report in English, in Markdown. Start with a one-paragraph summary. Then Part A, then
Part B. Keep it as short as the content allows.
