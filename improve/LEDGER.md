# Ledger

One entry per cycle, including `no change`, `inconclusive` and discarded candidates. Append at the end. Never edit an earlier entry. Write counts and causes in your own words; never copy text, IDs or names from a real run.

```markdown
## Cycle N, YYYY-MM-DD: <the change in a few words> (merged | discarded | inconclusive | no change)
Evidence: skill <commit>; <n> runs read, <n> rated, mean rating <x>; ideas used: <IDs>.
Earlier cycles: cycle <n> (#<pull request>) merged | discarded (<the owner's reason>) | inconclusive; field check: <figure> was <x>, is now <y>.
Cause: <your words>, seen in <n> runs.
Change: <files, one sentence>. Words the models read: <before> -> <after>.
Prediction: <figure, task or test; direction; what must not get worse; what would disprove it>.
Proof: <test name; eval labels; Astra's verdicts; the owner's changes to them>.
Result: <prediction true or false; decision>.
Calls: <claude -p> + <Codex>.
Field check to do: after <n> runs on the new version, expect <figure> to be <y>.
```

## Cycle 0, 2026-12-06: expert review and this folder (no change)
Evidence: skill d0cbbb5; no real runs read; `make test` passed (21 tests).
Earlier cycles: none.
Cause: two independent reviews of the code, prompts and eval kit (Fable 5.2 and Astra 6.2, maximum effort), then their check of this folder.
Change: added `improve/` and the `improve-shogun` project skill; no change to the Shogun skill. Words the models read: 2,312.
Prediction: none.
Proof: none.
Result: ideas I1 to I10 recorded in `IDEAS.md`; the review rounds are in `research/cycle-0/`.
Calls: 0 + 0 inside Shogun; the reviews ran outside it.
Field check to do: none.

## Kurama follow-up · 2026-12-18 (candidate)

I11 on e6a372e. Publish the existing caller contract in the README. No helper or prompt changes. Check the offline suite and Kurama’s approval and redraft paths. No live calls.
