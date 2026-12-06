# Shogun: expert brief, round 3 (closure check, BLOCKING only)

Context: `BRIEF-R1.md`, `BRIEF-R2.md`, your reports `r1-astra.md` and `r2-astra.md`, and the other
expert's round-2 report `r2-fable.md` (all in this folder). The lead architect applied all 8 of your
round-2 findings and all 7 of the other expert's findings to the uncommitted files in the clone
(`git diff` and `improve/`, `.claude/skills/improve-shogun/`). Two deliberate differences from your
proposed fixes:
- Judge isolation: instead of a separate environment, the judge runs `codex exec --json` and its verdict
  counts only if the event stream shows no tool action (checked by a one-line Python counter). The
  sample-task files are appended to the judge input and the question counts are removed with `sed`.
- Holdout: no rotating holdout per cycle. The README says no held-out task exists yet, the ledger must
  say a comparison used public tasks only, and an invented `h1` task is an open idea.

Your task: for each of the 15 round-2 findings, say `closed` or `open` in one line. Then report only
NEW blocking findings introduced by the changes (same criteria as round 2), at most 5, with Where,
Problem and Fix. Start with one line: `GO`, `GO with changes` or `NO-GO`. Do not change any file.
