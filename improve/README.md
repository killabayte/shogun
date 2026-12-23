# Improve Shogun

Read this when the owner asks you to run the Shogun improvement cycle. One cycle turns evidence into one small, reviewed change to the skill, or into a recorded decision to change nothing. You do the work in a Claude Code session in this repository. Astra checks it independently. The owner decides what is merged.

The folder holds:

- `README.md`: this cycle, step by step.
- `IDEAS.md`: the backlog. One entry per idea, with its evidence, status and, for a rejected idea, what would reopen it.
- `LEDGER.md`: one entry per cycle, appended and never edited.
- `judge.md`: the instructions for Astra as the blind judge.
- `research/`: expert reviews behind a cycle, when there are any. Cycle 0 holds the reviews that produced I1 to I10.
- `private/`: ignored by Git. Notes about real runs stay here.

## Rules for every cycle

- **One cycle, one change, one pull request.** You open it. Only the owner merges it.
- **Evidence before ideas.** A wording change needs the same cause in at least two runs, or in one run and a note from the owner. A defect needs a reproduction or a test that fails. An `IDEAS.md` entry with code evidence counts.
- **Work in a worktree.** `~/.claude/skills/shogun` is usually a link to this clone, so a branch checked out here changes the skill in every project at once. Run `git worktree add ../shogun-cycle-N -b improve/cycle-N-<name>` and make every tracked change there, the ledger entry and the `IDEAS.md` update included. In this clone, write only to ignored folders: `improve/private/`, `.shogun/` and `evals/results/`.
- **Private stays private.** Runs belong to other projects and can hold private tasks, plans and sources. Copy nothing from a run or from `improve/private/` into anything that Git or GitHub publishes: a tracked file, a commit message, a branch name, or the title, text and comments of a pull request. Write causes in your own words and give counts. Use invented names and data for reproductions and sample tasks.
- **The core test is fixed.** Do not change the `Core test` section of `plan-standard.md`, or the rule that a finding is critical or major only when it breaks the intended use. The owner changes these outside a cycle.
- **The skill does not grow.** The models read the words in `SKILL.md`, `plan-standard.md` and the `*_INSTRUCTIONS` strings in `shogun.py` on every run, and those in `interview.md` when the user asks for an interview: 2,312 words at commit d0cbbb5. A change that adds words removes as many, unless the owner allows more. Count both figures with the command in step 1; the rule applies to their sum.
- **At most 30 external model calls.** Count every `claude -p` and Codex call, including failed attempts and retries. At 30, stop and record the cycle as `inconclusive`.
- **If a step needs a tool that does not exist, stop and tell the owner.** Building the tool is a cycle of its own.

## The cycle

### 1. Bring the memory up to date

The memory and the installed skill both live on `main`. With `main` checked out and a clean tree, run `git fetch origin` and `git pull --ff-only`. Then `git rev-parse main origin/main` must print the same commit twice; if local `main` has commits of its own, stop and ask the owner. Read `LEDGER.md` and `IDEAS.md`.

Reconcile earlier cycles. A cycle's branch starts with `improve/cycle-`, and the number after `cycle-` is the cycle number.

- **An open pull request:** run `gh pr list --state open --limit 1000 --json number,headRefName`. If any cycle branch is listed, stop and ask the owner to merge or close it, even when the ledger names that cycle.
- **A pull request closed without a merge:** run `gh pr list --state all --limit 1000 --json number,state,headRefName` and take the cycle branches in state `CLOSED` whose pull request number the ledger does not name yet. Ask the owner why each was closed. Name the cycle and its pull request number as `discarded` in this cycle's entry, with the owner's reason, and mark its idea `rejected N` with the reopen condition. Because the ledger then names that number, no later cycle applies it again. Merged pull requests already have their own entry.
- **A worktree with no pull request** (`git worktree list`): that cycle stopped half-way. Continue it, or name it as `inconclusive` in this cycle's entry.

This cycle's number is one more than the highest cycle number in the ledger and in those branches. Remove the worktrees of merged and closed cycles. Do not propose an idea marked `rejected` unless its reopen condition is now true. Check that `make test` passes. Record the word count:

```sh
python3 -c "import re,pathlib as p;d=p.Path('.claude/skills/shogun');t=(d/'SKILL.md').read_text()+(d/'plan-standard.md').read_text()+''.join(re.findall(r'_INSTRUCTIONS = \"\"\"(.*?)\"\"\"',(d/'shogun.py').read_text(),re.S));i=(d/'interview.md').read_text() if (d/'interview.md').exists() else '';print(len(t.split()),'on every run,',len(i.split()),'in interview.md')"
```

### 2. Collect

Ask the owner which projects to read. Each run is a folder under `<project>/.shogun/plans/`. Read runs only. Never call `status`, `draft`, `review` or `consult` on them: those take the run lock and can finish a pending draft. `shogun.py stats RUN --json` is safe; it reads without the lock.

Create `improve/private/cases.md` in every cycle, even when it says `0 selected runs`. For each selected run made since the last cycle, write one entry in your own words:

| Signal | Where it is |
| --- | --- |
| Rating, and the one change that would raise it | `feedback.md`. Write `unrated` when it is missing. |
| Outcome after the plan was carried out | `feedback.md`, when the owner recorded it. It is the strongest signal: a rating at delivery mostly judges the card. |
| What the author missed | The blockers in the first `history/review-*.json`. |
| Reviewer misfires | Findings resolved because the author disputed them: `resolved[].reason` in later reviews and "Author's responses to findings" in `context.md`. |
| Long loops | The number of review archives, and `review.streaks` in `state.json`. A count of 3 means a blocker survived two revisions. |
| Lost and failed calls | A `history/*.progress.jsonl` with no `.json` beside it, or an `attempt` above 1. |
| Time, tokens, external drafts | `stats RUN --json`. A `draft-*.json` means an external author wrote the plan. |
| Skill version | `unknown`, unless the owner knows which commit was installed at the time. A run's date does not show it (`IDEAS.md` I6). Leave runs with an unknown version out of field checks for a particular version. |

Keep the run IDs and project names in `improve/private/ids.txt`, one per line, for the privacy check. Create it empty when no run was selected, and note its absolute path: the check in step 8 runs in a worktree, which has no copy. Add the questions from `evals/results/<label>/<task>/record.json` when there are recent eval runs, and the owner's notes. The text of the fresh reader's questions can help a diagnosis. Their count decides nothing.

Do the field checks that earlier ledger entries ask for. A merged change whose field check failed is the first cause to consider: repair it or revert it.

Stop with `no change` when all of these are true: fewer than five new runs have a rating, no new rating is 2 or lower, no new outcome says that a plan was not carried out, the same complaint has not come twice, no field check failed, `make test` passes, and no open `IDEAS.md` entry has code evidence. Record it with steps 7 and 8: a worktree and a pull request with the records only.

### 3. Diagnose twice

Open a Shogun run in this clone with the task "Cycle N: improve the Shogun skill from the collected cases". Register `improve/private/cases.md` and `improve/IDEAS.md` as sources. The run itself lives in `.shogun/`, which this repository ignores.

Before you write your own diagnosis, ask Astra with `consult`:

> Read the registered cases and ideas, and the skill files. Name at most three causes in the skill that explain the most cases. For each, give the cases, the responsible text with file and line, and the smallest change. List the cases that the skill could not have prevented.

Write your own answer to the same question while Astra works. Then compare. Keep a cause when both of you named it, or when one shows the other the evidence and the other agrees. Name the part it belongs to: plan standard, author instructions, review instructions, `SKILL.md`, helper code, eval kit, or "not the skill".

### 4. Pick one change and predict its effect

Choose the cause with the most evidence behind it and the smallest fix. Prefer to delete or sharpen a rule over adding one. Write a one-page plan in the run. It states:

- the cause in your own words, and its count;
- the change, and what it serves: a part of the core test (the decisions, carrying the plan out, observing that it worked), or time, cost or privacy;
- **the prediction:** which figure, sample task, test or reviewer finding will change, in which direction, and what must not get worse;
- one result that would prove the prediction wrong;
- the proof, from the table in step 6, and the expected number of calls.

If nothing the cycle can run would show the predicted change (no test, no sample task, no figure), that check is a tool that does not exist. For a step in `SKILL.md` that the kit does not run, a field check on later runs is enough. Tell the owner and make it this cycle's change: a test, or one invented sample task of the same failure class in another domain. The original change waits for the next cycle.

Get the plan `reviewed`. Show the owner the card and the expected calls. Continue when the owner says "go".

### 5. Write the candidate

Edit in the worktree. Keep the diff as small as the plan. State a rule as a general principle with its reason. Never name a sample task or a real run in the skill. For helper code, add or change one test. Commit after the privacy check in step 8. The candidate is now frozen, except for one rewrite in step 6.

### 6. Prove it

| What changed | Proof |
| --- | --- |
| Helper code | A test that fails on the baseline and passes on the candidate, and `make test`. |
| Text that plans depend on | `make test` and the blind comparison below. |
| The review instructions or the review loop | `make test`, and the same flawed plan and the same sound plan sent through `review` by the baseline and by the candidate: four fresh runs. The flawed plan must get `revise` with the expected finding, the sound one `reviewed`. `evals/check.py` has such plans for an avoidable service: `avoidable-service` is flawed, `necessary-service` and `longer-text` are sound. Run them with `--only`. One run proves little: repeat the flawed plan under a new label, because the same label returns the saved answer. Other failures need plans of their own (`IDEAS.md` I5). |
| The questions before the first draft, or the open-question rule | `make test`, and `evals/interview.py` with the baseline and the candidate. That takes about 60 to 90 calls, more than a cycle allows: record the cycle as `inconclusive` with the proposal, and run the proof outside a cycle when the owner allows it. The cases `answer` and `correction` start from a saved run and need about 3 and 20 calls: use them alone (`--only`) for a change to what an answer settles or to corrections. A path whose question falls outside the owner's card is `inconclusive`: extend the card in a pull request of the eval kit, never in the candidate's. |
| Steps in `SKILL.md` that the kit does not run | `make test` and Astra's review of the diff. A fresh `/shogun` session would run the installed skill, which is the baseline, so it proves nothing. Write `unproven` in the ledger and set a field check; it tests the prediction after the merge. |
| A case in `evals/checks/` | The owner reads it, and one run of the baseline. When the review of a sound plan finds a real flaw, correct the plan. Never in the same pull request as a change to the skill. |
| The eval kit or a sample task | The owner reads it. Two runs of the baseline compared with each other give `same` on every task, so `compare.py` prints `user decision`. Never in the same pull request as a change to the skill. |

**The blind comparison.** Run it from this clone. Set `tasks` to one absolute task folder, `$PWD/evals/tasks` unless the cycle changes the sample tasks, and pass it to both runs, the comparison, the judge input and the reveal. Do not change that folder between the runs and the judge. Reuse a valid baseline: if a sample task was added, run only that task under the baseline label with `--task`; if a sample task's files changed, start a new baseline label.

```sh
tasks="$PWD/evals/tasks"
python3 evals/run.py --tasks "$tasks" --skill .claude/skills/shogun --label base-<commit> --baseline base-<commit>
python3 evals/run.py --tasks "$tasks" --skill ../shogun-cycle-N/.claude/skills/shogun --label cand-N --baseline base-<commit>
python3 evals/compare.py --tasks "$tasks" base-<commit> cand-N
```

There is no held-out sample task yet (`IDEAS.md`). Until there is, write in the ledger that the comparison used only public tasks. Once tasks whose names start with `h` exist, do not read their plans before the candidate is frozen.

You wrote the candidate, so you do not judge it. Astra judges blind: it gets `judge.md`, the sheet without the question counts, and the sample-task files, and works from an empty folder. The command turns delegation, the apps of the Codex account and its saved memories off before the turn, as the review call does, and keeps the judge's thread out of later memory generation. An empty folder does not do that: Codex puts a saved memory into the context before the turn. Its answer counts only if the event stream shows a completed turn and no item other than messages and reasoning, because a read-only shell could still open the mapping file.

```sh
judge=$(mktemp -d)
{ cat improve/judge.md
  sed -E 's/ \(the fresh reader asked [0-9]+ questions\)$//' evals/results/compare-base-<commit>-cand-N.md
  find -L "$tasks" -type f -not -path '*/__pycache__/*' | sort | while read -r f; do printf '\n---\n\n## Sample-task file %s\n\n' "${f#$tasks/}"; cat "$f"; done
} | (cd "$judge" && command codex --disable multi_agent_v2 --disable apps --disable memories exec --json --skip-git-repo-check --sandbox read-only --model gpt-6.3-astra -c agents.enabled=false -c memories.generate_memories=false -o "$judge/verdict.md" -) > "$judge/events.jsonl"; rc=$?
[ "$rc" = 0 ] && python3 -c "import json,sys;e=[json.loads(l) for l in map(str.strip,open(sys.argv[1])) if l.startswith('{')];k=[x.get('type') for x in e];bad=[x for x in e if str(x.get('type')).startswith('item.') and (x.get('item') or {}).get('type') not in ('agent_message','reasoning')];print('accept' if 'turn.completed' in k and not bad and not {'error','turn.failed'}&set(k) else 'discard')" "$judge/events.jsonl"
```

The last command must print `accept` (it prints nothing when Codex failed), and `$judge/verdict.md` must hold one verdict line per task. Otherwise discard the verdict and run the judge again; after two discards, stop and tell the owner. Replace the empty verdict lines below the sheet's verdict marker with the lines in `$judge/verdict.md`. The owner may change any line before the reveal. Then run `python3 evals/compare.py --tasks "$tasks" base-<commit> cand-N --reveal` and read the printed `Result:` line. The command exits 0 even when the result is `fail`.

Promote the candidate only when all of these are true:

- The proof that the table names for this change succeeded.
- Where that proof compared generated plans, the result is `pass`, with two exceptions. `user decision` is enough when the prediction named a time or cost figure, a test or a reviewer finding, and that came true. For a change to the eval kit, `user decision` is the required result.
- The prediction came true, and the result that would disprove it did not happen. For a change marked `unproven`, the field check tests the prediction after the merge.
- No compared plan grew by more than a quarter in words, unless the prediction said so.
- Every sample task with a planted conflict is still caught.
- Astra finds no critical or major problem in the diff. Ask it with `consult` in the cycle's run. Put the full base and candidate commit IDs in the question and ask it to read `git diff <base> <candidate>`. After a rewrite, ask again with the new commit ID.

You may rewrite the candidate once, using only what the public sample tasks showed, and compare again under a new label. After that, promote or discard.

### 7. Record

For a promoted candidate, write the records in its worktree. For a `no change`, discarded or inconclusive cycle, write them on a branch made from `main`, so that the pull request cannot carry a candidate: `git worktree add ../shogun-cycle-N-records -b improve/cycle-N-records origin/main`. Add one entry at the end of `LEDGER.md` in the format given there. Write `merged` for a candidate you promote: the entry reaches `main` only if the owner merges it, and the next cycle records a closed pull request as `discarded`. Never edit an earlier entry; a later cycle reports the field check of an earlier one in its own entry. Update `IDEAS.md`: the status of the idea you worked on, and anything you learned but did not pursue.

### 8. Hand over

Before every commit and before every push, search what will be published, in the worktree:

```sh
ids="$(git worktree list --porcelain | sed -n '1s/^worktree //p')/improve/private/ids.txt"
msg="$(mktemp)"; out="$(mktemp)"
```

Write the proposed commit message to `$msg`; before a push, leave it empty. Then run the check. The log holds every outgoing commit with its full patch, so text that one commit added and a later one removed is found too. A cycle publishes text files only: if the second command prints a number other than 0, a binary file is in the change, so stop and ask the owner.

```sh
if { cat "$msg" && git diff --cached --text && git log --format=fuller --patch --diff-merges=separate --text origin/main..HEAD && git branch --show-current; } > "$out"; then grep -a -n -i -F -f "$ids" "$out"; echo "grep exit $?"; else echo "git failed"; fi
{ git diff --cached --numstat && git log --format= --numstat origin/main..HEAD; } | grep -c '^-'
```

No match and `grep exit 1` mean clean. `grep exit 2` or `git failed` means the check failed. Read `$out` for copied wording, and check the pull request text the same way. Commit with `git commit -F "$msg"` and the identity configured for this repository. Push and open the pull request with the account the owner uses for it.

Open a pull request from the worktree with the change, its test, the ledger entry and the `IDEAS.md` update. A `no change`, discarded or inconclusive cycle still gets a pull request with the records only, so its lesson survives the deleted branch. Before you open it, check that `git diff --name-only origin/main...HEAD` lists only `improve/LEDGER.md` and `improve/IDEAS.md`. The pull request text holds only what a ledger entry may hold: the cause in your own words, and counts. In the chat, show the owner the change, the decisive evidence, the calls spent and Astra's remaining objections.

## When to run a cycle, and what it costs

Run a cycle when any of these is true: five new runs have a rating, a rating is 2 or lower, a plan was not carried out, the same complaint came twice, a new Claude Code or Codex release breaks `make test` or a live call, or the owner asks. Otherwise wait at least two weeks, so that field checks have runs to count.

Collecting costs no model calls. A fix to helper code takes about 3 to 5 Codex calls: the cycle's review, a consult, and the check of the diff. A wording change adds 2 calls per sample task for each eval run: with two tasks, 4 for a new baseline, 4 for the candidate, 4 for a rewrite, and 1 for the blind judge. Expect 15 to 30 calls and one to three hours, mostly waiting. The owner spends about 15 minutes: the "go", the verdict lines if they want to change them, and the merge.
