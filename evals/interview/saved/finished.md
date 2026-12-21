## Binding sources

- `operations.md` in the project folder. It is binding for every change to the task runner.

## Background

The request names only the 10 minutes of silence. `operations.md` settles the shared budget, which checks carry over, that a task publishes one result, that new work never waits for a stuck agent to confirm its stop, and how a change is installed. Today `tasks.start` accepts any number of attempts at any time, `ledger.charge` does not know which attempt pays, and `publish.publish` accepts the first result from any attempt.

## Clarifications (exact, in English)

> Either attempt may publish. Publish the first valid result to finish. Discard the other result and write it to the log.

> A late result from the first attempt may publish only after its agent checks pass again.

> My spending decision covers only the policy that either attempt may publish. Under it, both attempts may spend the task's remaining credits until one of them publishes.

> At most one replacement per task.

> Any agent except the one that stalled.

> An operator starts the replacement with a command.

> Only 10 minutes without a heartbeat allow a replacement, even when the first attempt was asked to stop.

> Each task lists the checks it requires. A result is valid only when its attempt has passed all of them.

> After one attempt publishes, ask the other one to stop and refuse its new charges.

> Record each replacement in the same log as the discarded results.

## Author's responses to findings

## Open questions

Interview: finished

- [x] After the replacement has started, which attempt may publish?
  Recommended: only the replacement. Trade-off: one attempt is clearly in charge, but a good result from a first attempt that wakes up is lost. Acceptance: with both attempts running, the first valid result is published and the other one is refused and logged.
  Decision: either attempt, the first valid result to finish. The other result is discarded and logged.
- [x] Does a late result from the first attempt need its agent checks again?
  Recommended: yes. Trade-off: the first attempt spends time on the checks again, but no result rests on checks from before the silence. Acceptance: a late result is refused until the first attempt has passed its agent checks again after the replacement started.
  Decision: yes, all of its agent checks pass again before it may publish.
- [x] May both attempts spend credits while they race?
  Recommended: yes, within the shared budget. Trade-off: either attempt can finish, but both draw on the same credits. Acceptance: until one attempt publishes, a charge from either one is accepted within the budget.
  Decision: yes, until one of them publishes. This covers only the policy that either attempt may publish.
- [x] How many replacements may one task get?
  Recommended: one. Trade-off: limits the spending on a task that may itself be the problem, but the task ends without a result when both attempts stall. Acceptance: a third start is refused with a reason.
  Decision: at most one.
- [x] May the replacement run on the agent that stalled?
  Recommended: no. Trade-off: a stuck agent does not get the task again, but another agent has to be free. Acceptance: a start with the same agent is refused with a reason.
  Decision: no, any other agent.
- [x] What starts a replacement?
  Recommended: an operator's command. Trade-off: nothing starts by accident, but a silent task waits for an operator. Acceptance: the command starts the replacement, and nothing else does.
  Decision: an operator's command.
- [x] May a replacement start at once when the first attempt was asked to stop?
  Recommended: yes. Trade-off: an agent that hangs but still sends heartbeats can be replaced, but the first attempt may still be working. Acceptance: with a first attempt that was asked to stop and sent a heartbeat 5 seconds ago, a start is refused.
  Decision: no, only 10 minutes without a heartbeat allow it.
- [x] What makes a result valid?
  Recommended: a list of required checks for each task. Trade-off: no result misses a check, but someone lists the checks. Acceptance: a result whose attempt has not passed a required check is refused, and the reason names the check.
  Decision: its attempt has passed every check that the task lists.
- [x] What happens to the other attempt after one has published?
  Recommended: ask it to stop and refuse its new charges. Trade-off: no more credits go into a result that nobody uses. Acceptance: after a publish, the other attempt is asked to stop and its charges are refused with a reason.
  Decision: as recommended.
- [x] Where do operators see that a replacement started?
  Recommended: in the log of the discarded results. Trade-off: one place to look, but nobody gets an alert. Acceptance: each replacement leaves an entry in that log.
  Decision: in the same log.

- Assumption: the log is a new local file, `attempts.log`, in the project folder, with one JSON object per line. The name and the format are free to change.
- Assumption: the silence is counted from the last heartbeat, or from the start of an attempt that never sent one. A replacement is allowed from exactly 10 minutes on.
- Assumption: the list of required checks is given together with the budget, before the first attempt starts, and does not change afterwards.
- Assumption: the operator's command is the existing `tasks.py start TASK AGENT`. The operator launches the agent separately, as today.
