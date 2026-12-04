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

- Split stages only where a reviewer could accept one and reject its neighbour.
- Keep the length proportional to the task. Leave out a part rather than fill it with nothing.
