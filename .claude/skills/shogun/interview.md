# Requirements interview

Ask one decision per turn, then end the turn.

## Record

Under `## Open questions`, write `Interview: in progress`, and replace it with `Interview: finished` when it ends. Each open decision is an item, which holds the plan while it is unchecked:

```markdown
- [ ] May a customer cancel an order after it ships?
  Recommended: no. Trade-off: fewer refunds, or more support calls. Acceptance: cancelling a shipped order is refused with a reason.
```

Check the item (`- [x]`) and add `Decision:` only when the user's words settle it. If you still need confirmation, leave it open and ask again. Clarifications get only the user's exact words, never a question, a proposal or your summary. A safe default is a line `- Assumption: ...` that the user can override. It settles only a reversible detail that the request and sources leave open. It never weakens a requirement, waives a binding source or chooses between product outcomes.

## Each turn

1. Read the request, sources, code, documentation and every answer. Never ask what they settle.
2. Choose the open decision that most changes the result: the outcome, success measures, scope, cost limits, failure recovery or a choice that is hard to undo. Close the items that earlier answers made moot. An answer settles another decision only if it rules out the alternatives. Otherwise keep that decision open.
3. Record it, then ask it with the recommendation, the trade-off and the effect on acceptance, and offer each option as a full sentence. If a reply settles it but would not tell a reader of Clarifications what was decided, ask once for the decision in the user's words.
4. Before finishing, reconsider every assumption. If changing it would change what users can do, what they pay or what counts as success, ask the owner first. When no material decision is open, write `Interview: finished` and continue with step 2 of `SKILL.md`. A fully specified request gets no question.

## The user can

- **Pause** and continue later from the record.
- **Correct.** Append the new words and keep the old. Mark the old decision `Superseded:`, reopen what depended on it and close what it made moot. The plan then needs another review.
- **Finish early.** Write `Interview: finished` and show three lists: confirmed decisions, assumptions the user can override, and decisions still open. An open item keeps the plan pending. Finishing never approves implementation.
