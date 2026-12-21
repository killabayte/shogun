## Binding sources

- `operations.md` in the project folder. It is binding for every change to the task runner.

## Background

The request names only the 10 minutes of silence. `operations.md` settles the shared budget, which checks carry over, that a task publishes one result, and that new work never waits for a stuck agent to confirm its stop. Today `tasks.start` accepts any number of attempts at any time, `ledger.charge` does not know which attempt pays, and `publish.publish` accepts the first result from any attempt.

## Clarifications (exact, in English)

## Author's responses to findings

## Open questions

Interview: in progress

- [ ] After a second agent has started the retry, may the first attempt still publish its result if it turns out to be alive?
  Recommended: no, only the retry may publish. Trade-off: the published result always comes from the attempt that is known to be in charge, but a good result from a first attempt that wakes up is refused. Acceptance: once the retry has started, publishing from the first attempt is refused with a reason. With the alternative, the attempt that publishes first wins and the other one is refused.
- [ ] After the retry has started, may the first attempt still spend credits from the task's shared budget?
  Recommended: depends on the publishing decision; no if only the retry may publish. Trade-off: refusing protects the credits left for the retry, but a first attempt that wakes up may not be able to finish. Acceptance: once the retry has started, a charge from the first attempt is refused with a reason, or is accepted within the shared budget.
- [ ] May a third attempt start when the retry also sends no heartbeat for 10 minutes?
  Recommended: no, a person decides. Trade-off: limits the spending on a task that may itself be the problem, but the task waits for a person. Acceptance: a third start is refused with a reason, or is accepted after 10 minutes of silence from the second attempt.

- Assumption: the silence is counted from the last heartbeat, or from the start of an attempt that never sent one.
