NO-GO

| Finding | Status | Closure check |
|---|---|---|
| Astra 3 · Blind judge | `open` | The documented example returned `discard`. Replaying it with one valid leading space on the command-event line returned `accept`. [Event filter](../../../improve/README.md#L122) |
| Astra 7 · Existing host projects | `closed` | I2 now specifies a plans-local `*` and a regression for the reported case where `.shogun/.gitignore` already contains an unrelated rule. [I2](../../../improve/IDEAS.md#L17) |
| Fable 1 · Promotion across proof types | `open` | Calibration now accepts `user decision`. Step 4 still defers a handoff whose prediction can only be tested after merge, so it cannot reach the field-check exception in step 6. [Selection rule](../../../improve/README.md#L85) · [Promotion rule](../../../improve/README.md#L131) |
| Fable 2 · Ledger path to `main` | `closed` | Each cycle outcome has a branch on which to write the records and submit them for owner review. [Record step](../../../improve/README.md#L140) |
| Fable 3 · Previous-cycle recovery | `open` | An open cycle PR with 1,000 newer repository PRs falls outside the listing. Recovery can classify its worktree as having no PR. [PR lookup](../../../improve/README.md#L30) |
| Round 3 #1 · Judge acceptance | `open` | A stand-in judge emitted both task verdicts and a completed turn, then exited `1`. The documented validator still printed `accept`. [Invocation and check](../../../improve/README.md#L121) |
| Round 3 #2 · Discarded candidate in records PR | `closed` | Step 7 forks the records branch from `main`, leaving the discarded commit on its candidate branch. [Branch creation](../../../improve/README.md#L140) |
| Round 3 #3 · Judge receives a different brief | `open` | For a symlinked brief, `copytree` supplies its contents to the drafter and `find -type f` omits it from the judge input. The judge never checks the recorded hashes. [Runner copy](../../../evals/run.py#L94) · [Judge input](../../../improve/README.md#L120) |
| Round 3 #4 · Replayed rejection | `closed` | Recovery reads the ledger first and skips a previously recorded closure, preventing that rejection from overwriting a later acceptance. [Reconciliation](../../../improve/README.md#L28) |
| Round 3 #5 · Identifier-list location | `closed` | Collection records the absolute path and creates an empty list for zero selected runs. An unreadable list fails the publication check. [Collection](../../../improve/README.md#L59) · [Publication check](../../../improve/README.md#L144) |

## New blocking findings

### 1. An existing plans-local ignore file can expose private runs

**Where** — I2 writes `.shogun/plans/.gitignore` only “when that file is absent.” [I2](../../../improve/IDEAS.md#L17)

**Problem** — If the host’s only Shogun ignore rule is `cache/` in that file, `init` skips the write. `git add -A` can then stage the new run’s task and context. The previous parent-level `*` covered this host.

**Fix** — Preserve existing entries and ensure `*` is the final effective rule on every `init`. Add this host to the dry-run regression.

### 2. A records-only PR can publish unrelated local commits

**Where** — Step 7 starts the branch at `main`. Step 8 checks `git diff --name-only main...HEAD`. [Branch creation](../../../improve/README.md#L140) · [PR file check](../../../improve/README.md#L146)

**Problem** — A clean local `main` one commit ahead of `origin/main` passes `git pull --ff-only`. If that commit edits `shogun.py`, the records branch inherits it. The local file and commit checks omit it, and the GitHub PR includes it.

**Fix** — After fetching, verify that local `main` and `origin/main` resolve to the same commit. Create the records branch from the verified remote base and check outgoing files and commits against it.

### 3. A recorded closure hides a reopened PR

**Where** — “Skip every cycle that has its own entry … or is named in a later entry” precedes the open-PR check. [Reconciliation](../../../improve/README.md#L30)

**Problem** — If cycle 5 records the closure of cycle 4 and the owner later reopens cycle 4’s PR, recovery skips it even when GitHub returns `OPEN`. Cycle 6 can start while the earlier candidate awaits a decision.

**Fix** — Check all open cycle PRs first. Use the ledger to skip only a previously recorded terminal outcome for that PR number.