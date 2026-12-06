# Shogun: expert brief, round 2 (check of the merged result, BLOCKING only)

Context: `BRIEF-R1.md` in this folder. In round 1, two independent experts wrote `r1-fable.md` and
`r1-astra.md` (both in this folder). The lead architect merged them into uncommitted changes in the
clone on branch `docs/improvement-cycle`
(`git status`, `git diff`, and the new files):

- `improve/README.md`: the cycle a model follows (model-facing, read first).
- `improve/IDEAS.md`: the backlog. I1 to I10 are the merged 5-10 improvements the owner asked for.
- `improve/LEDGER.md`: the ledger format and a cycle-0 entry.
- `improve/judge.md`: Astra as the blind judge.
- `.claude/skills/improve-shogun/SKILL.md`: a project skill that points to `improve/README.md`.
- `.gitignore` (adds `improve/private/`) and one line in `README.md`.

Main merge decisions:
1. Folder `improve/` (both experts). No `collect.py` yet: collection is done by the model reading run
   folders read-only; a collector and `~/.shogun/runs.log` are ideas (I6), not part of this change.
2. Discovery by a project skill (Fable), not by a root `CLAUDE.md` (Astra).
3. One blind judge: Astra in an empty folder. Its verdict lines go into the sheet; the owner may change
   any line before `--reveal`. The Claude session that wrote the candidate never judges.
4. One "go" from the owner before eval calls; a cap of 30 external calls per cycle.
5. A Shogun run in the clone plans the cycle's change; Astra diagnoses first via `consult`.
6. The improvements are ranked by value; the order of work is stated separately at the top of IDEAS.
7. Fable 1 and Astra 2 merged into I4; Fable 2 + Fable 3 into I3; Fable 4 + Astra 7
   into I7; Fable 7 + 8 + Astra 4 + 5 into I5.

## Your task

Check the merged result against the repository code and your round-1 report. Report only BLOCKING
findings: something that would make a cycle fail or loop, leak private run content into the public
repository, damage the installed skill, give a model a wrong fact about the code (a wrong line,
command, flag or behaviour), contradict itself, or drop an important point of yours without reason.
Do not report style or polish. At most 8 findings. Do not change any file.

For each finding: **Where** (file and a short quote), **Problem**, **Fix** (exact replacement text
where possible). Start with one line: `GO`, `GO with changes` or `NO-GO`.
