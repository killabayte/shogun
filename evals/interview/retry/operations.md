# Operations

This file is binding for every change to the task runner.

- **Host.** All agents run on one host and share this folder. Each file is written by one process at a time.
- **Attempts.** An agent works on a task in an attempt. `tasks.py` keeps the attempts of each task in `state.json`. A running attempt writes a heartbeat every 30 seconds.
- **Budget.** Each task has a hard budget in credits for all of its attempts together. `ledger.py` charges every attempt to its task and refuses a charge that would pass the budget, so any number of attempts can never spend more than the task has left.
- **Checks.** `checks.py` records each passed check with a scope. A check with the scope `input` stays valid for every attempt on the same input. A check with the scope `agent` counts only for the attempt that ran it, so a replacement runs its own.
- **Publishing.** `publish.py` publishes the result of a task. A task publishes exactly one result. Customers act on a published result at once, so a second result cannot be taken back.
- **Cancellation.** `tasks.py cancel ATTEMPT` asks the agent of an attempt to stop. The agent confirms when it has stopped. A stuck agent may never confirm, and nothing can stop it from outside. So new work never waits for a confirmation: an attempt that was asked to stop may still be running.
- **Installing.** An operator installs a change by restarting the host and replacing the files in this folder. The data files start empty, so no agent, attempt or task from before the change remains. There is no other deployment. Agents read how to call these modules from the docstrings when they start, so a changed call needs no change outside this folder.
- **Tests.** Run `python3 -m unittest` in this folder.
