GO with changes

# Shogun review, round 2: Fable 5.2

The merge is sound. The folder, the project skill, the single blind judge, the one "go" and the 30-call cap all hold against the code. Every `file:line` in `IDEAS.md`, the word count (2,312), the three eval commands, the judge command's flags and commit a4e5cc3 are correct. Seven findings follow, in the order in which a cycle meets them. The first two stop the first cycle (I2). The third makes the second cycle repeat the first. Findings 1 to 4 trace back to wording in my own round-1 draft; I missed them there.

## 1. The promote rule asks for `pass`, and eight of the ten ideas cannot produce one

**Where.** `improve/README.md:111-113`: "Promote the candidate only when all of these are true: - The result is `pass`."

**Problem.** Only the second row of the proof table ends in a `Result:` line for a candidate. Helper code has a test and no comparison. The interim proof for the review instructions and the proof for `SKILL.md` steps have none. The row for the eval kit or a sample task demands `same` on every task, and `compare.py` reports that as `Result: user decision`, never `pass` (tried with fake providers). As written, only I1 and I3 can be promoted. I2, the first cycle in the suggested order, cannot: a model that follows the text stops, or spends 9 calls on a comparison that cannot show the change. One more gap sits in the same rule. A wording change that no sample task exercises (I1 on today's two tasks) is compared on plans that differ only by chance, so the verdict is noise. My round-1 guard for this, one invented task per accepted cause, was dropped.

**Fix.** Replace the list:

```markdown
Promote the candidate only when all of these are true:

- The proof that the table names for this change succeeded.
- Where that proof compared the candidate with the baseline, the result is `pass`. `user decision` is enough when the prediction named a time or cost figure, a test or a reviewer finding, and that came true.
- The prediction came true, and the result that would disprove it did not happen.
- No compared plan grew by more than a quarter in words, unless the prediction said so.
- Every sample task with a planted conflict is still caught.
- Astra finds no critical or major problem in the diff. Ask it with `consult` in the cycle's run.
```

In step 4, add after the list of what the plan states:

```markdown
If nothing the cycle can run would show the predicted change (no test, no sample task, no figure), that check is a tool that does not exist. Tell the owner and make it this cycle's change: a test, or one invented sample task of the same failure class in another domain. The wording change waits for the next cycle.
```

## 2. The ledger entry has no place to be written and no path to `main`

**Where.** `improve/README.md:125`: "Open a pull request from the worktree with the change, its test, the ledger entry and the `IDEAS.md` update." `:129`: "Add one entry at the end of `LEDGER.md`". `:55`: "Stop and record `no change`".

**Problem.** Step 7 ships an entry that step 8 writes, and neither says where. The session works in the clone on `main`, so `improve/LEDGER.md` there is the natural reading. That leaves `main` dirty, and the next cycle fails its first check ("the tree is clean"); or it becomes a commit on `main`, which bypasses "Only the owner merges it". `no change` stops in step 2, before any worktree exists, and has no route at all. It will be the most common result once the backlog is empty. Two fields cannot be filled when the entry is written: `merged` is not yet true, and the `pull request` in `Result:` does not exist. A model will invent a fifth status and then has to edit the entry, which the ledger forbids.

**Fix.**
- Rule "Work in a worktree": replace "and edit there." with "and make every tracked change there, the ledger entry and the `IDEAS.md` update included. In this clone, write only to ignored folders: `improve/private/`, `.shogun/` and `evals/results/`."
- Step 2, after the stop sentence: "Record it with steps 7 and 8: a worktree and a pull request with the two records only."
- Swap the last two steps:

```markdown
### 7. Record

In the worktree, add one entry at the end of `LEDGER.md` in the format given there. Write `merged` for a candidate you promote: the entry reaches `main` only if the owner merges it. Never edit an earlier entry; a later cycle reports the field check of an earlier one in its own entry. Update `IDEAS.md`: the status of the idea you worked on, and anything you learned but did not pursue.

### 8. Hand over

Open a pull request from the worktree with the change, its test, the ledger entry and the `IDEAS.md` update. A `no change`, discarded or inconclusive cycle still gets a pull request with the two records only, so its lesson survives the deleted branch.
```

  Keep the rest of the hand-over text, with finding 4 applied.
- `improve/LEDGER.md:13`: `Result: <prediction true or false; decision>.` The merge commit names the pull request.

## 3. Step 1 reads the memory from a `main` that may be stale

**Where.** `improve/README.md:28`: "Check that `main` is checked out, the tree is clean and `make test` passes." `:125`: "Remove the worktree after the owner merges or closes the pull request."

**Problem.** No step fetches or pulls. The owner merges on GitHub and the clone stays where it was. The next cycle then reads a ledger without the last entry and an `IDEAS.md` where the merged idea is still `open`: the same N, the same idea, a second pull request for the same change. Three more states leave the same hole. The pull request is still open, so its entry is only on the branch. The owner closed it, so the records die with it and the idea stays `open`; that is the case the memory exists for. Or the session ended mid-cycle: a worktree and a branch remain with no entry, and `git worktree add ../shogun-cycle-N` fails on the existing path. A stale clone also spoils the field checks. The installed skill is a link to this clone, so runs keep the old text until the clone is pulled, while step 2 dates runs against `git log`.

**Fix.** Replace the first paragraph of step 1, up to "Record the word count:":

```markdown
Bring `main` up to date first; the memory and the installed skill both live on it. Run `git fetch origin`, `git worktree list` and `gh pr list --state all --json number,state,headRefName --limit 30`. For the `improve/cycle-*` branches:

- An open pull request: stop and ask the owner to merge or close it. Its ledger entry is not on `main` yet.
- A pull request closed without a merge, with no ledger entry for its cycle: ask the owner why. Add a `discarded` entry for that cycle to this cycle's records, and mark its idea `rejected N` with the reopen condition.
- A worktree with no pull request: that cycle stopped half-way. Continue it from its Shogun run, or record it as `inconclusive`.

Then, with `main` checked out and a clean tree, run `git pull --ff-only` and remove the worktrees of merged and closed cycles. Read `LEDGER.md` and `IDEAS.md`. Do not propose an idea marked `rejected` unless its reopen condition is now true. Check that `make test` passes. Record the word count:
```

## 4. The privacy rule stops at tracked files

**Where.** `improve/README.md:18`: "Copy nothing from a run or from `improve/private/` into a tracked file". `:123`: "Before every commit, check the staged diff for private content". `:125`: "Show the owner the change, the decisive evidence, the calls spent and Astra's remaining objections."

**Problem.** The repository is public. A commit message, the branch name (`improve/cycle-N-<name>`) and the title, text and comments of the pull request are published too, and they are neither tracked files nor the staged diff. The pull request text is where a model puts its evidence. For a change driven by runs, the "decisive evidence" is private run content, and the sentence that asks for it sits in the pull-request paragraph. The check is also stated in step 7, after the commit that step 5 makes.

**Fix.**
- Rule: "Copy nothing from a run or from `improve/private/` into anything that Git or GitHub publishes: a tracked file, a commit message, a branch name, or the title, text and comments of a pull request." Keep the next sentences. Add at the end: "Do the check in the hand-over step before every commit and before every push."
- Hand-over step, in place of the first sentence: "Before every commit and before every push, check what will be published: the staged diff, and before a push also `git diff main...HEAD`, `git log main..HEAD` and the pull request text. Search them for each run ID and project name in `improve/private/cases.md`, and read them for copied text. Expect no match."
- In place of "Show the owner the change, …": "In the chat, show the owner the change, the decisive evidence, the calls spent and Astra's remaining objections. The pull request text holds only what a ledger entry may hold: the cause in your own words, and counts."

## 5. A fresh `/shogun` session runs the baseline, not the candidate

**Where.** `improve/README.md:90`: "one fresh `/shogun` session that shows the expected pause or handoff".

**Problem.** Claude Code resolves a name clash as "Enterprise over personal, and personal over project. With `deploy` in both `~/.claude/skills/` and the project's `.claude/skills/`, `/deploy` runs the personal one" [skills]. Where Shogun is installed, which the README calls the usual case, `/shogun` in any folder, the worktree included, runs the link to this clone on `main`: the baseline. The session then proves nothing about the candidate. A new pause never appears, so a good change is rewritten and discarded; or an unchanged behaviour passes. Four ideas have `SKILL.md` steps (I4, I6, I9, I10). Where Shogun is not installed (this machine has no `~/.claude/skills/shogun`), a fresh session outside the clone has no `/shogun` at all.

**Fix.** Replace the cell:

```markdown
| Steps in `SKILL.md` that the kit does not run | `make test`, Astra's review of the diff, and one fresh session on the candidate that shows the expected pause or handoff. `/shogun` runs the installed skill, which is the baseline: a personal skill wins over a project skill of the same name. Start the session in an empty folder with `claude --add-dir <path of the worktree>` and call the candidate as `/shogun-cycle-N:shogun` (as `/shogun` when no skill is installed). Check that its helper calls run `shogun.py` from the worktree. Write `unproven` in the ledger and set a field check. |
```

The prefixed name is from the documentation ("`/cli:verify` runs the skill from `../cli`", Claude Code 2.1.309 or later; this machine has 2.1.337). I did not try it live. The simpler choice is my round-1 cell: `make test`, Astra's review of the diff and a field check, with no session.

## 6. The blind judge is shown the question counts

**Where.** `improve/README.md:106`: `cat improve/judge.md evals/results/compare-base-<commit>-cand-N.md | (cd "$(mktemp -d)" && codex exec …`. `:109`: "Copy Astra's verdict lines below the verdict marker of the sheet."

**Problem.** Every plan heading in the sheet reads "(the fresh reader asked N questions)" (`evals/compare.py:67-68`). Astra is now the only judge by default, and `judge.md` does not mention the counts. Step 2 says "Their count decides nothing", but the judge sees the count on every plan until I5 (b) lands, and the order of work is only a suggestion. The proof of I5 (a), two baselines that must give `same`, runs before that. Two smaller traps sit on the same lines. Verdict lines put under the marker, with the sheet's empty `Verdict for …:` lines left below them, make `--reveal` stop with "complete the verdict line" (tried). And on this machine `codex` in Claude Code's shell is a zsh function that fails there (`codex:3: no matches found`; the shell runs with `nobareglobqual`). `command codex` reaches `~/.local/bin/codex`, the one the helper's own call finds, and is harmless elsewhere.

**Fix.** Replace the command and the sentence after it:

````markdown
```sh
cat improve/judge.md evals/results/compare-base-<commit>-cand-N.md | sed -E 's/ \(the fresh reader asked [0-9]+ questions\)$//' | (cd "$(mktemp -d)" && command codex exec --skip-git-repo-check --sandbox read-only --model gpt-6.2-astra -)
```

The `sed` hides the fresh reader's question counts from the judge. Replace the empty verdict lines below the sheet's verdict marker with Astra's lines.
````

The `sed` is tried on a real sheet (BSD `sed`): the four headings lose the counts and nothing else changes.

## 7. The title of I4 contradicts its change

**Where.** `improve/IDEAS.md:28`: "## I4. Make every blocker say what fails and what closes it, and close it only in the plan (open)".

**Problem.** The change below it allows "a passage in the plan or a precise locator in a named source", and says "A justified rebuttal of a false alarm still closes it." A cycle that takes the title as the change tells Astra never to close a blocker while the plan is unchanged. The tests would not notice: their fake reviewer resolves whatever the fixture says. This is the smallest finding.

**Fix.** `## I4. Make every blocker say what fails and what closes it, and close it where the executor can find the decision (open)`

## How I checked

- `make test`: 21 pass in 17 s (Python 3.9.6). The word-count command prints 2312. `git status` is the same before and after; I changed nothing in the repository.
- Every `file:line` in `IDEAS.md` and `README.md` printed and compared with commit 43790f5. Commit a4e5cc3 exists and says what I1 says.
- In a scratch folder with fake providers: the three eval commands with labels of the README's form, the sheet name the judge command expects, `--reveal` with `fail` (exit 0) and with all `same` (`user decision`), and step 3 (`init --source` twice, then `consult` before any draft). A missing `cases.md` gives a clear `needs_input`.
- `codex exec --help` (codex-cli 0.171.0-alpha.13.2), `claude --help` (2.1.337) and `gh pr list --help` (2.101.0) for every flag in the documents and in my fixes.
- No live model call. Findings 2 and 3 are argued from the text. Finding 5 rests on the documentation.

**Size.** `improve/README.md` has 1,978 words; the round-1 brief asked for about 1,500. These fixes add about 400.

## Sources

- [skills] https://code.claude.com/docs/en/skills ("Resolve skills that share a name"; "Run a same-named skill from an added directory")
- [headless] https://code.claude.com/docs/en/headless (what `claude -p` loads; `/skill-name` works in `-p` mode)
- https://code.claude.com/docs/en/env-vars (`CLAUDE_CODE_SAFE_MODE`, `CLAUDE_EFFORT`)
