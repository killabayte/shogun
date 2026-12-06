NO-GO

## Round-2 findings

| Finding | Status | Closure check |
|---|---|---|
| Astra 1 · Helper promotion | `closed` | I2 can qualify through its baseline/candidate regression and `make test`. |
| Astra 2 · Review of the candidate diff | `closed` | The `consult` question names both full commit IDs. A rewrite changes the question and its cache key. |
| Astra 3 · Blind judge | `open` | The shipped fixtures reach the judge and the counts are hidden. The event check still accepts a stream that shows a command. |
| Astra 4 · Holdout | `closed` | The README discloses the public-only comparison, requires that disclosure in the ledger, and leaves `h1` open. |
| Astra 5 · Reviewer regression | `closed` | The flawed/sound pair remains a permanent four-run check. Expected outcomes stay outside the copied fixture. |
| Astra 6 · Private case selection | `closed` | The owner selects projects, zero selected runs still produces `cases.md`, and identifiers have a separate file. |
| Astra 7 · Existing host projects | `open` | If `.shogun/.gitignore` already contains only `cache/`, I2 skips the write and private plans remain stageable. Add a plans-local ignore rule and cover this host in the regression. [I2](../../../improve/IDEAS.md#L17) |
| Astra 8 · Ledger timing and owner rejection | `closed` | Records precede the PR, `merged` takes effect when the entry reaches `main`, and the next cycle can record an owner rejection. |
| Fable 1 · Promotion across proof types | `open` | Two baseline runs judged `same` return `user decision`, but calibration still falls under the conditional `pass` rule. A handoff explicitly marked `unproven` also cannot demonstrate its behavioral prediction before merge. [Proof table](../../../improve/README.md#L98) · [Promotion rule](../../../improve/README.md#L127) |
| Fable 2 · Ledger path to `main` | `open` | The writing order and `no change` route are fixed. The prescribed branch still contains the candidate after a discard. |
| Fable 3 · Previous-cycle recovery | `open` | The clone fast-forwards, but filtering after `--limit 50` can miss an older open cycle PR. Previously recorded closures are also processed again. |
| Fable 4 · Publication privacy | `closed` | The rule now covers commit messages, branch names, PR titles, bodies and comments. |
| Fable 5 · Candidate handoff evidence | `closed` | The workflow labels the handoff `unproven` and schedules a field check. |
| Fable 6 · Counts and verdict insertion | `closed` | On a sheet generated in memory, `sed` removed all four heading counts and `--reveal` accepted the replaced verdict lines. |
| Fable 7 · I4 title | `closed` | The title allows closure wherever the executor can find the decision, consistent with the body. |

## New blocking findings

### 1. The judge counter accepts a recorded command

**Where** — “The last command must print `0`.” [Judge check](../../../improve/README.md#L119)

**Problem** — I ran the exact counter on OpenAI’s published JSONL example. It printed `0` even though the stream contains `item.started` for `ls`, a final agent message, and `turn.completed`. An empty stream also printed `0`. [Codex JSONL example](https://learn.chatgpt.com/docs/non-interactive-mode)

**Fix** — Require a successful process exit, a completed turn and a complete verdict. Inspect every `item.*` event from its first appearance. Accept only message and reasoning items, and reject tool activity, unknown items, errors and incomplete streams.

### 2. A records-only PR can ship the discarded candidate

**Where** — “Commit after the privacy check” followed by “a pull request with the records only.” [Candidate commit](../../../improve/README.md#L89) · [Handover](../../../improve/README.md#L143)

**Problem** — By the time the proof fails, the candidate is already committed. Appending a ledger commit on that branch leaves the failed change in the PR. Merging the discard record would install the change it says was discarded.

**Fix** — For a discarded or inconclusive candidate, create the records branch from current `main` and carry over only the ledger and idea updates. Before opening the PR, verify that `git diff --name-only main...HEAD` lists only those record files.

### 3. The judge can receive a different brief from the drafter

**Where** — “Pass the same `--tasks` folder to every command,” followed by `for f in evals/tasks/*/*`. [Task selection](../../../improve/README.md#L101) · [Judge input](../../../improve/README.md#L117)

**Problem** — If a cycle changes the workshop brief in its worktree and runs both drafts against that fixture, the judge still receives the original clone’s brief. The glob also omits nested sources that the runner copies and fingerprints. [Runner manifest](../../../evals/run.py#L48)

**Fix** — Use one absolute task root for both runs, comparison, judge input and reveal. For each compared task, load its fixture files by the recorded relative paths and verify their hashes before judging.

### 4. An old rejection can overwrite a later acceptance

**Where** — “A pull request closed without a merge … mark its idea `rejected N`.” [Cycle recovery](../../../improve/README.md#L31)

**Problem** — Every cycle processes the same closed PR while it remains in the listing. If new evidence reopens the idea and a later PR merges it, the next cycle can mark the accepted idea rejected again.

**Fix** — Fast-forward and read the ledger before reconciling PRs. Record each processed PR number once and apply only unseen outcomes. Look up known cycle branches directly so the repository-wide 50-PR cutoff cannot hide an open cycle.

### 5. The privacy check looks for its identifier list in the wrong worktree

**Where** — “Search them for each line of `improve/private/ids.txt`.” [Collection](../../../improve/README.md#L57) · [Publication check](../../../improve/README.md#L141)

**Problem** — Collection writes the ignored list in the original clone. A separate candidate worktree has no copy. Running the check there either stops publication on a missing file or skips the identifiers it was meant to detect. [Ignore rule](../../../.gitignore#L5)

**Fix** — Capture the list’s absolute path during collection and create an empty file for zero selected runs. Read that path when checking the candidate worktree’s staged diff and outgoing commits. Treat an unreadable list as a failed check.