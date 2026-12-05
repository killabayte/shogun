# Plan standard

The author writes to this standard and the reviewer judges against it.

## Core test

A plan is the set of decisions an executor cannot make alone. A newcomer with only the named sources and this plan can carry it out and observe that it worked.

## Always present

- **Outcome:** who gets what, and how anyone can tell it worked.
- **Scope and non-goals.** Name what the plan leaves out, including risks it deliberately does not guard against, such as unlikely misuse of a tool that one person runs locally.
- **Ordered stages,** each under a `## Stage N: <title>` heading with a distinct title, one deliverable and its checks. One stage is fine.
- **Assumptions the author settled,** marked so the user can override them.

## Open questions block readiness

Ask them, or settle them as marked assumptions, before review.

## Include when it applies

- Decisions with rejected alternatives, when there was a real choice.
- Evidence and versions, when facts can change.
- Rollback, when a step is hard to undo.
- Compatibility and rollout, when existing users or data are affected.
- Promote-or-discard criteria, when a stage is an experiment.
- Handoff notes, when a specific executor will run the plan.

## Writing checks

- Use `Check: <action>. Expect: <observable result>`.
- For conditional behaviour, use `When <condition>, <observable result>`.
- Never use "TBD", "handle edge cases", "add tests as needed" or "validate the result".
- Check the behaviour people rely on. Do not plan a test for every conceivable misuse.

## Size

- Keep the length proportional to the task. For a small change (a few files, one stage, one pull request), aim for about one page, roughly 500 words: one outcome, the affected files, the decisive checks, and non-goals and assumptions in a line each.
- State each rule, requirement and decision once, then refer back to it.
- Expand only for a consequential decision: one that is hard to undo, affects existing users or data, or was chosen over a real alternative.
- Split stages only where a reviewer could accept one and reject its neighbour.
- Leave out a part rather than fill it with nothing.
- Reviewers raise length only when it hides or repeats a decision. They do not ask a small plan for sections it does not need.

## Example: a small change

```markdown
# Shorten the status output

Outcome: `tool status` prints one line per run, so a user can scan many runs at once.
Non-goals: the JSON output is unchanged. Assumption (override if wrong): a run without a title shows its ID.

## Stage 1: One line per run
Files: `tool.py` (`status()`), `tests/test_tool.py`.
Check: run `python3 tool.py status` with two runs. Expect: two lines, each `<id> <state>`.
Check: run `make test`. Expect: all tests pass.
```
