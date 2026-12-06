# Shogun review, round 1: Fable 5.2

**Summary.** Shogun's core is sound and should stay as it is: the `reviewed` status is bound to a digest of the inputs, findings keep their IDs until Astra closes them, paid answers are replayed, and one short standard governs author and reviewer. The gaps are around that core. A blocker does not have to say what would close it until two revisions have failed. The author is judged by rules it is never shown, and no rule asks the reviewer to check that the things a plan names exist. A finished review is thrown away if a file changes while it runs, and the new `stuck` signal is lost when a blocker returns under a new ID. The eval kit measures a first draft, at an effort the product no longer uses by default, with the operator's own Claude Code configuration loaded, and it never runs the review that is the product. Runs record no skill version, so a rating cannot be tied to the text that produced the plan. Part A gives nine changes, one pull request each. Part B proposes a folder, `improve/`, where a cycle is one Shogun run on Shogun itself: collect, diagnose twice (Claude and Astra separately), pick one change with a written prediction, prove it, open a pull request, record it, and check the same figure on real runs later.

## Part A: nine improvements, ranked

**How I checked.** I read every file in the brief and the history since the redesign, and ran `make test` (21 pass, Python 3.9.6). I reproduced items 4, 5 and 9 with the test suite's fake providers in a scratch folder, and tried the fixes for items 4 and 5 on a scratch copy: about 20 lines together, and 20 of 21 tests pass unchanged (the other one pins today's behaviour). I made no live model call and had no real runs to read, so items 1 to 3 are gaps argued from the text, each with the check that would confirm it. The repository is untouched. Bracketed links are listed at the end.

**Keep as it is.**
- The digest-bound `reviewed` status, stable finding IDs, "omitted findings stay open" and no change of level under one ID (`shogun.py:362-380`, `:707-720`); replay by prompt hash; the read-only reviewer and the metadata-only progress log.
- One plan standard with the core test, read into both prompts at call time. At most three questions, the plain ten-line card, English files with the user's language in chat.
- The effort lookup: `CLAUDE_EFFORT` is a documented variable in Bash subprocesses [env], so `SKILL.md:31` is right.
- The blind sheet with a human verdict and question counts as information only; a standard-library helper; a 17-second test suite with fake providers.

### 1. Make every blocker say what fails and what closes it

- **Problem.** The design promises that each finding gives "the condition for closing it" (`REDESIGN.md:29`). The reviewer is only asked that detail "suggest how to settle it" (`shogun.py:61-62`), in one free-text field (`shogun.py:41`). The missing part is requested only after a blocker has survived two revisions: "ask Astra for the concrete failing scenario: the inputs, the steps and the wrong result" (`SKILL.md:41`). By then the user has paid for two drafts and two `xhigh` reviews of a finding the author could not aim at.
- **Change.** In `REVIEW_INSTRUCTIONS`, add after that sentence: "For a critical or major finding, write three labelled parts. `Fails when:` the inputs, the steps and the wrong result. `Evidence:` the source and where to find it. `Closes when:` the observable change that will make you resolve it." In `SKILL.md` step 4, the `revise` bullet becomes: make `Closes when` true, or dispute `Fails when` with evidence. No schema change, so old archives stay valid. One assertion in the handoff test.
- **Effect and check.** In new runs every blocker carries the three labels (Part B's collector counts them). Reviews per run and stuck blockers per run fall on the new skill version. With item 7, the number of reviews on the planted-conflict task does not rise.
- **Cost.** 1 hour. Low risk: findings get longer.

### 2. Show the author the checks it is judged by, and require a check that proves the stage

- **Problem.** The core test ends with "observe that it worked" (`plan-standard.md:7`), but the rules for checks cover only their form (`plan-standard.md:29-34`). The standard's own example ends with "Check: run `make test`. Expect: all tests pass." (`plan-standard.md:56`), which passes before the change too. Two more rules exist only on the reviewer's side: "Trace each binding requirement to a stage check" (`shogun.py:69`) and scope expansion, "Rate it major, and move such ideas to a 'Later' list" (`shogun.py:73-75`). Neither kind of author sees them: the external planner gets `AUTHOR_INSTRUCTIONS` and the standard, and the session reads the standard (`SKILL.md:30`). A first draft can earn a major for a rule only the reviewer was given, and each one costs a draft and a review.
- **Change.** Three lines in `plan-standard.md`, which both prompts already include (`shogun.py:819-820`): "Give every binding requirement at least one check." "In each stage, at least one check must fail before the stage is done and pass after it. A check that passes either way, such as a full test run, guards against regressions; it does not show that the stage worked." "Put ideas beyond the request under `## Later`, not in a stage." Shorten the matching reviewer bullets so that the total does not grow.
- **Effect and check.** A blind comparison of baseline and candidate (`evals/compare.py`). In review mode (item 7), fewer blockers at the first review. The handoff test asserts that the sentences reach both prompts, as it does for the core test today (`tests/test_shogun.py:142`).
- **Cost.** 1 to 2 hours and one comparison (8 to 16 calls). Risk: longer plans; the Size rules and the blind verdict guard against that.

### 3. Have the reviewer check that what the plan names exists

- **Problem.** `REVIEW_INSTRUCTIONS` (`shogun.py:52-80`) covers requirements, an executor's questions, length, scope, reversals and severity. Nothing asks the reviewer to compare the files, functions, commands, options and versions in the plan with the repository. A plan that names something that does not exist reads as complete. The eval cannot see it either: its fresh reader has no files (`evals/run.py:66-75`). Astra probably checks some of this unprompted; nothing makes it reliable.
- **Change.** One reviewer bullet: "Check the files, symbols, commands, options and versions the plan relies on against the sources and the repository. One that does not exist, or does not behave as the plan says, is a finding; rate it major when a stage depends on it." One line in the standard: "Name files, symbols and commands as they exist today, and mark what the plan creates as new."
- **Effect and check.** Plant one stale name in the item 7 task: its context names a script that the repository has renamed. The reviewed plan must use the real name; the kit records yes or no. On real runs, fewer outcomes "carried out with changes" that were caused by a wrong name (item 9 records outcomes).
- **Cost.** 1 hour. Risk: longer reviews; `stats` shows the added tool actions and time.

### 4. Keep a review the user has paid for

- **Problem.** If the plan, the context or a source changes while a review runs, the answer is discarded: `shogun.py:853-854` raises before the archive is saved (`:857-858`). Reproduced: the reviewer returns a major finding while one line is added to `context.md`; the command exits 2, `history/` holds no review, `status` shows no findings and `stats` reports 0 calls. A consult in the same situation is kept (`shogun.py:737-755`). The skill invites the collision: reviews run in the background (`SKILL.md:13`), and every remark the user makes must be written to `context.md` (`SKILL.md:39`).
- **Change.** For `review`, record the answer against the digest it was given, and return `status` with `stale_inputs: true`. The status is `draft` because the current digest differs, so nothing unreviewed can become `reviewed`. The findings are kept, and the next review continues their IDs. Keep the error for `draft`, which writes `plan.md`. About 12 lines; change the one test that pins today's behaviour (`tests/test_shogun.py:276-278`).
- **Effect and check.** That test now expects `draft`, the finding, one archive and one call in `stats`. How often this happens is unknown. To measure it today, count `history/*.progress.jsonl` files with no `.json` beside them.
- **Cost.** 1 to 2 hours. Low risk; tried on a scratch copy.

### 5. Notice a run that does not converge

- **Problem.** `stuck` follows one finding ID (`shogun.py:344-359`, threshold at `:728`). A blocker that comes back under a new ID starts again at 1, and the instructions tell the reviewer to open a new ID whenever the level changes (`shogun.py:63-64`). Reproduced: six reviews, the same objection as `retry-1` to `retry-6`, no `stuck` at any point. A run in which each revision earns a different blocker is not flagged either. Nothing tells the user that the fourth `xhigh` review in a row has failed.
- **Change.** Count the reviews in a row that end with a critical or major finding. Reset the count on a clean review or a new user decision, with the fingerprints that `streaks` already uses. From the fourth, `status` returns `rounds: N`. One bullet in `SKILL.md`: tell the user in plain words what is still open and what the run has cost (`stats RUN`), and ask whether to continue, narrow the scope or accept the risk. This is a question, not a limit, so it fits the design (`REDESIGN.md:43`). About 10 lines and one test.
- **Effect and check.** The reproduction shows `rounds: 4` at the fourth review, and no value after a new clarification. In collected runs, no run goes past four reviews without a user decision.
- **Cost.** 1 to 2 hours. Risk: the threshold is a guess; make it one constant.

### 6. Give the external planner no edit tools, and report what it was denied

- **Problem.** Astra runs with `--sandbox read-only` (`shogun.py:554`). The planner runs `claude -p` with the user's own permissions (`shogun.py:566-568`). Allow rules apply in `-p` runs [headless], so a user who allows `Edit` or broad `Bash` gives them to a call that should only plan. The README promises a read-only shell for the reviewer only (`README.md:67`). In the other direction, a `-p` run starts in Manual mode, where "a call that needs approval is denied unless something approves it" [headless]. Web, MCP and many shell calls then fail. The result lists them in `permission_denials` [headless], and the helper ignores that field (`shogun.py:571-583`). "Both models can read sources and use the tools available to them" (`README.md:40`) is then not true for the planner, and nobody is told.
- **Change.** Add `--disallowedTools Edit,Write,NotebookEdit` to the draft call: "A bare tool name removes the matching tools from Claude's context" [cli]. Save the names and counts of denied tools in the archive, without their inputs, and return them from `draft` as `denied_tools`. One bullet in `SKILL.md`: fetch that material in the session and add it to context, or tell the user which permission to allow. One line in the README.
- **Effect and check.** A test with the fake `claude` (its `envelope` exists already, `tests/test_shogun.py:36`) asserts the flag and the returned names. On a live draft that needs a web page, `denied_tools` names the tool.
- **Cost.** 2 hours. Risk: a new flag on the draft call; confirm it once with a live `claude`.

### 7. Evaluate the reviewed plan, on a task with a planted conflict

- **Problem.** The kit drafts and asks a fresh reader (`evals/run.py:100-112`). It never calls `review`, so a change to the review instructions or to the loop cannot be measured, and the review is what the product adds. Neither sample task has a binding source that contradicts the request, although that is the README's own example ("the old client can still read the export", `README.md:23`) and the first case in the redesign (`REDESIGN.md:11`, `:62-64`).
- **Change.** (a) A third task, `a3-old-client`: the request is to rename an export field; a specification says version 1 clients are supported until a date; `clients/v1_reader.py` still reads the old name. An `expect.json` lists what the plan must name, and `run.py` records whether it does. (b) A `--review` flag: after the draft, loop `review` and `draft` for at most three reviews. Record the findings per level for each review, the final status, and where the conflict was caught: in the draft, at review N, or never. `compare.py --reveal` prints this beside the verdicts. Offline tests with a fake `codex`.
- **Effect and check.** One baseline run shows where the conflict is caught today. Items 1 to 3 then have a number to move.
- **Cost.** 4 to 5 hours, and about 10 live calls to calibrate the task: if every draft catches the conflict, bury it deeper. Review mode adds up to 5 calls per task.

### 8. Remove three biases from the eval kit

- **Problem.** (a) The kit drafts at `xhigh` (`evals/run.py:23`). The product default has been `high` since commit 9fea580 (`shogun.py:20`). (b) The "fresh reader, with no tools" (`README.md:77`) is not isolated. `--tools ""` "doesn't affect MCP tools" [cli]. Without `--bare`, a `-p` run loads hooks, skills, MCP servers, auto memory and `CLAUDE.md` "as an interactive session would, including anything configured in the working directory or `~/.claude`" [headless]. `--bare` is no answer, because it "doesn't use your subscription login" [headless]. Results therefore depend on the operator's own setup. (c) The blind sheet prints each plan's question count in its heading (`evals/compare.py:67-68`), so the judge sees the figure that is meant to be "information only".
- **Change.** (a) Call `init` without setting flags, so that the skill under test drafts with its own defaults; record the settings that `init` returns. Keep the reader pinned. (b) Set `CLAUDE_CODE_SAFE_MODE=1` in `child_env()` (`evals/run.py:34-37`). Safe mode turns off `CLAUDE.md`, skills, plugins, hooks, MCP servers and auto memory, and "Authentication, model selection, built-in tools, and permissions work normally" [debug]. (c) Print the counts only with `--reveal`, where they appear already (`evals/compare.py:92-94`).
- **Effect and check.** Offline tests: the draft uses `high`, the child environment has the variable, the sheet has no count. One live run confirms that safe mode still drafts.
- **Cost.** 2 hours. Low risk.

### 9. Make each run a private record that can serve as evidence

- **Problem.** A run cannot be tied to the skill text that produced it: archives hold no skill version and no time (`shogun.py:840-847`). Runs live under each project's `.shogun/plans/`, and nothing lists them. `feedback.md` has no fixed lines (`SKILL.md:46`), and the rating is asked before anyone has carried out the plan, so nothing records whether the plan held. And `init` does not hide the run from Git. Reproduced in a new repository: `git status` lists `task.md`, `context.md`, `state.json` and the source links as untracked, so one `git add -A` publishes them. This repository ignores `.shogun/` only for itself (`.gitignore:1`).
- **Change.** In the helper: add `skill` (12 hex digits of a SHA-256 over the three skill files, as `evals/run.py:54-63` does) and a UTC time to every archive. At `init`, append the run path to `~/.shogun/runs.log`, best effort, and write `.shogun/.gitignore` with `*` when `init` creates `.shogun/`. In `SKILL.md`: `feedback.md` starts with `Rating: N/5` and `Raise by one: ...`. When the user returns to a delivered run, ask once how it went, and add `Outcome: as written | with changes | not carried out` and what changed.
- **Effect and check.** One test: the archive has `skill`, the index has the path, and `git status` in a new repository shows nothing. Part B's collector can then group ratings, reviews and minutes by version.
- **Cost.** 3 hours, best as two pull requests (helper, then `SKILL.md`). Assumption to confirm: Niten reads the run folder from disk and not from Git history. If it needs tracked plans, write the ignore file only on request.

**Seen, not ranked.** A progress stream for drafts (`--output-format stream-json --verbose`). `SHOGUN_PLANNER=inherit`, so that a session on another model writes the plan itself. A `list` command for resuming. CI tests only the runner's Python, not 3.9 (`.github/workflows/ci.yml:7-10`, `README.md:11`). After an explicit planner asks for input and the user makes the session the author, `review` keeps returning the old request until `draft` is called (reproduced). `TOOL_ITEMS` is pinned to Codex 0.167.0 (`shogun.py:24`); this machine has 0.171. All of these belong in `IDEAS.md`.

**Order of work.** Items 8, 7 and 9 first, about a day: they make items 1 to 3 measurable and they feed Part B. Items 4 to 6 are independent and need only tests.

## Part B: a self-improvement cycle the models can run

### 1. Signals

| Signal | Where it is today | How a cycle gets it |
| --- | --- | --- |
| Rating, and the one change that would raise it | `<project>/.shogun/plans/<id>/feedback.md`, free text | Fixed first lines (item 9); `collect.py` reads them |
| Outcome after the plan was carried out | Nowhere | The `Outcome:` line (item 9). It is the strongest signal: the rating at delivery mostly judges the card |
| What the author missed | The first `history/review-*.json`, in `response.findings` | `collect.py` lists the blockers of each run's first review |
| Reviewer misfires | `resolved[].reason` in later reviews, and "Author's responses" in `context.md` | Listed for each run in the private cases; the model classifies them |
| Stuck blockers and long loops | `state.json` (`review.streaks`), the number of review archives, `rounds` (item 5) | `collect.py` |
| Lost and failed calls (Codex only; a failed draft leaves no trace) | A `*.progress.jsonl` with no `.json` beside it; an `attempt` above 1 | `collect.py` |
| Time, tokens, who wrote the plan | History entries; a `draft-*.json` means an external draft | `collect.py`, from the same data as `stats RUN --json` |
| Skill version of a run | Nowhere | The `skill` field (item 9); older runs count as "unknown" |
| Fresh-reader questions, blind verdict sentences | `evals/results/`, ignored by Git | Read in step 6. The text of the questions helps diagnosis; the count decides nothing |
| The owner's notes, issues from other users | Chat, memory, GitHub | One line in `improve/IDEAS.md`, added at any time |
| Breakage from a new CLI or model | `make test`, the first live call | Step 1 of the cycle |

Runs are scattered across projects. The smallest fix is one line per run in `~/.shogun/runs.log`, written by `init` (item 9). For older runs, `collect.py` takes project folders as arguments. It only reads: it never calls `status`, which takes the run lock and can finish a pending draft. Nothing leaves the machine.

### 2. The cycle, and who decides

Eight steps, in full in the draft below: read the memory, collect, diagnose twice, pick one change and predict its effect, write the candidate, prove it, hand over, record.

| | Claude session | Astra | Owner |
| --- | --- | --- | --- |
| Diagnosis | Names the causes | Names the causes separately, before it sees Claude's | Adds notes |
| The one change | Writes the plan and the prediction | Reviews the plan, as in any Shogun run | Says "go" before any eval call |
| Proof | Runs the tests and the kit | Judges blind; reviews the diff | Judges blind |
| Merge | Opens the pull request | None | Merges or closes |

Three things go beyond today's kit. The prediction is written before the eval. Two blind judges must not contradict each other. And the eval is only the gate: the field check on real runs is the verdict.

### 3. Guardrails

| Risk | Guard |
| --- | --- |
| Overfitting to the sample tasks | Causes come from real runs, never from eval output. Rules are general principles and never name a task. Tasks named `h*` are held out; the first should be an operations change with an ordering constraint. One rewrite at most. Each accepted cause may add one invented task of the same failure class in another domain, in its own pull request, up to eight tasks. |
| Optimising the question count | Counts are hidden until the reveal (item 8) and decide nothing. Both judges use the core test. No plan may grow by more than a quarter. A planted conflict is checked by name, not by a reader. |
| Drift from the core test | The `Core test` section and the severity rule are fixed. Each change says which part of the core test it serves. The word budget makes a new rule displace an old one (the models read about 2,300 words today). The handoff test already pins the first sentence (`tests/test_shogun.py:142`). |
| Cost runaway | Collecting is free and has a stop rule. The owner says "go" before any eval call. A cap of 40 calls, one candidate, one rewrite, and a reused baseline. Review mode only for changes to the review. |
| Leaking private content | Raw cases stay in `improve/private/`, ignored by Git. The ledger holds counts and causes in the model's own words. `collect.py --check` fails when an added line shares eight words in a row with a run, or names a run ID or a project folder. Sample tasks are invented, never copied. The owner reads every pull request. |
| Noise read as progress | When the tasks or the reader change, compare the baseline with a second baseline run; a task where a judge finds a winner cannot carry a decision alone. |
| Breaking the skill in use | The installed skill is a link to the clone (`install.py:11-15`), so candidates live in a worktree. |

### 4. Memory between cycles

`LEDGER.md` gets one entry for every cycle, including "no change" and discarded candidates: the cause, the prediction, the proof, the result and the calls spent. Entries are never edited; a later cycle reports the field check of an earlier one in its own entry. `IDEAS.md` has one line per idea with its status and, for a rejected idea, the condition that reopens it. The eval labels (`base-<commit>`, `cand-N`) are named in the ledger, so a result can be found again in `evals/results/`.

### 5. Cadence and cost

Run a cycle after ten rated runs, after a rating of 2 or lower, after a plan that was not carried out, or when a release breaks the tests or a live call; otherwise not more often than every two weeks. A cycle stops for free when the evidence is thin. A code fix costs about 5 Codex calls. A wording change costs 20 to 35 calls and one to three hours, and about 15 minutes of the owner's time.

### 6. The folder

```
improve/
├── README.md     The cycle, step by step. The file a model reads first (draft below).
├── LEDGER.md     One entry per cycle, appended and never edited: cause, prediction, proof, result, calls.
├── IDEAS.md      One line per idea: open, accepted or rejected, the evidence, and what would reopen it.
├── collect.py    Reads local runs. Prints figures per skill version and the word budget. Writes the private details. `--check` guards commits.
├── judge.md      Six lines for Astra as the second blind judge (below).
└── private/      Ignored by Git: `cases.md`, the figures as JSON, and the fingerprints that `--check` compares.
.claude/skills/improve-shogun/SKILL.md   Five lines: "Read improve/README.md and follow it." It makes "run the Shogun improvement cycle" find the folder. `install.py` does not install it.
.gitignore        One more line: `improve/private/`.
```

`collect.py` is about 150 lines of standard-library Python. The folder works before items 7 and 9 land: the collector then takes project folders as arguments and reports versions as unknown, and the rule "if a step needs a tool that does not exist, stop" covers `--review`.

`judge.md`:

```markdown
You see pairs of plans, X and Y, for the same task. You have only this sheet.
For each task, decide which plan a newcomer with only the task and the plan could carry out
with fewer wrong turns, and could then observe that it worked.
Prefer the plan that settles what the other leaves open. Do not prefer a plan because it is longer.
Answer with one line per task and nothing else:
Verdict for <task>: X better | Y better | same - <one sentence>
```

Astra reads the sheet from an empty folder, so the mapping file is out of reach:

```sh
cat improve/judge.md evals/results/compare-<base>-<cand>.md | (cd "$(mktemp -d)" && codex exec --skip-git-repo-check --sandbox read-only --model gpt-6.2-astra -)
```

`.claude/skills/improve-shogun/SKILL.md`:

```markdown
---
name: improve-shogun
description: Runs one improvement cycle for the Shogun skill in this repository. Use when the owner says "run the Shogun improvement cycle".
---
Read `improve/README.md` in this repository and follow it. $ARGUMENTS
```

**Draft of `improve/README.md`** (about 1,350 words):

````markdown
# Improve Shogun

Read this when the owner asks you to run an improvement cycle. One cycle turns evidence from real runs into one small, reviewed change to the skill, or into a recorded decision to change nothing. You do the work in a Claude Code session. Astra checks it independently. The owner decides what is merged.

## Rules for every cycle

- **One cycle, one change, one pull request.** You open it. Only the owner merges it.
- **Evidence before ideas.** A change to wording needs the same cause in at least two runs, or in one run and a note from the owner. A defect needs a reproduction.
- **Work in a worktree.** `~/.claude/skills/shogun` is a link to this clone, so a branch checked out here changes the skill in every project at once. Run `git worktree add ../shogun-cycle-N -b improve/N-<name>` and edit there.
- **Private stays private.** `collect.py` writes to `improve/private/`, which Git ignores. Copy nothing from it into a tracked file: no task, plan or feedback text, no file names, project names or run IDs. Write causes in your own words and give counts. Run `python3 improve/collect.py --check` before every commit.
- **The core test is fixed.** Do not change the `Core test` section of `plan-standard.md`, or the rule that a finding is critical or major only when it breaks the intended use. The owner changes these outside a cycle.
- **The skill does not grow.** `collect.py` prints how many words the models read. A change that adds words removes as many, unless the owner allows more.
- **At most 40 live model calls.** Count every `claude -p` and Codex call. At 40, stop and record what you have.
- **If a step needs a tool that does not exist, stop and tell the owner.** Building it is a cycle of its own.

## The cycle

### 1. Read the memory

Read `LEDGER.md` and `IDEAS.md`. Do not propose an idea marked `rejected` unless its "reopen when" condition is now true. Check that the branch is `main`, the tree is clean and `make test` passes.

### 2. Collect

Run `python3 improve/collect.py`. It reads the runs listed in `~/.shogun/runs.log` and in any project folders you pass. It prints one line per skill version: runs, ratings, outcomes, reviews per run, minutes, blockers at the first review, stuck blockers and lost calls. It writes the details of each run to `improve/private/cases.md`.

Do the field checks that earlier ledger entries ask for. A change whose field check fails is the first cause to consider: repair it or revert it.

Stop and record "no change" when all of these are true: fewer than five new runs have a rating, no new rating is 2 or lower, no new outcome says that a plan was not carried out, `IDEAS.md` has no new note, and no field check failed.

### 3. Diagnose twice

Open a Shogun run in this clone with the task "Cycle N: improve the Shogun skill from the collected cases". Register `improve/private/cases.md` as a source.

Before you write any diagnosis into the run, ask Astra with `consult`:

> Read sources/cases.md and the skill files. Name at most three causes in the skill that explain the most cases. For each, give the cases, the responsible text with file and line, and the smallest change. List the cases that the skill could not have prevented.

Write your own answer to the same question while Astra works. Then compare. Keep a cause when both of you named it, or when one shows the other the cases and the other agrees. Name the part each cause belongs to: plan standard, author instructions, review instructions, `SKILL.md`, helper code, eval kit, or "not the skill".

### 4. Pick one change and predict its effect

Choose the cause with the most runs behind it and the smallest fix. Prefer to delete or sharpen a rule over adding one. Write a one-page plan in the run. It states:

- the cause in your own words, and its count;
- the change, and what it serves: a part of the core test (the decisions, carrying the plan out, observing that it worked), or time, cost or risk;
- **the prediction:** which figure or sample task will change, in which direction, and what must not get worse;
- the proof, from the table in step 6.

Get the plan `reviewed`. Show the owner the card and the expected number of calls. Wait for "go".

### 5. Write the candidate

Edit in the worktree. Keep the diff as small as the plan. State a rule as a general principle with its reason. Never name a sample task or a real run in the skill. For helper code, add or change one test. Commit. The candidate is now frozen, except for one rewrite in step 6.

### 6. Prove it

| What changed | Proof |
| --- | --- |
| Helper code | A test that failed before and passes now, and `make test`. |
| Text that plans depend on | `make test` and the blind comparison below. |
| The review instructions or the review loop | The same, with the kit's `--review` mode. |
| Steps in `SKILL.md` that the kit does not run | `make test`, Astra's review of the diff, and a field check. Write "unproven" in the ledger. |
| The eval kit or a sample task | The owner reads it, and two runs of the baseline compared with each other give `same`. Never in the same pull request as a change to the skill. |

**The blind comparison.** Run it from this clone and reuse a valid baseline.

```sh
python3 evals/run.py --skill .claude/skills/shogun --label base-<commit> --baseline base-<commit>
python3 evals/run.py --skill ../shogun-cycle-N/.claude/skills/shogun --label cand-N --baseline base-<commit>
python3 evals/compare.py base-<commit> cand-N
```

Tasks named `h*` are held out: do not read their plans before the candidate is frozen.

Two judges read the sheet, and neither sees the mapping file. Astra goes first: start Codex read-only in an empty folder and give it `improve/judge.md` followed by the sheet. Keep its verdict lines out of the sheet and away from the owner. Then the owner completes the sheet, and you run `--reveal`.

Promote the candidate only when all of these are true:

- The result is `pass`. For a change that targets time or cost, `user decision` is enough when the predicted figure moved.
- The judges do not contradict each other. Where Astra preferred the baseline and the owner the candidate, count the task as `same`.
- The prediction came true.
- No plan grew by more than a quarter in words, unless the prediction said so. The fresh reader's question counts decide nothing.
- Each sample task with a planted conflict is still caught.
- Astra finds no critical or major problem in the diff. Ask it with `consult`.

You may rewrite the candidate once, using only what the `a*` tasks showed, and compare again under a new label. After that, promote or discard.

### 7. Hand over

Run `python3 improve/collect.py --check`. Open a pull request from the worktree: the change, its test, the ledger entry and the `IDEAS.md` update. A discarded candidate still gets a pull request, with the two records only. Remove the worktree after the owner merges or closes it.

### 8. Record

Add one entry at the end of `LEDGER.md`. Never edit an earlier entry.

```markdown
## Cycle N, YYYY-MM-DD: <the change in a few words> (merged | discarded | no change)
Evidence: skill <commit>; <n> runs read, <n> rated, mean rating <x>.
Earlier field checks: cycle <n>: <figure> was <x>, is now <y>.
Cause: <your words>, seen in <n> runs.
Change: <files, one sentence>.
Prediction: <figure or task, direction, what must not get worse>.
Proof: <test name; labels; both judges' verdicts>.
Result: <prediction true or false; decision; pull request>.
Calls: <claude -p> + <Codex>.
Field check to do: after <n> runs on the new version, expect <figure> to be <y>.
```

In `IDEAS.md`, keep one line per idea: its status (`open`, `accepted N` or `rejected N`), the evidence so far and, for a rejected idea, the condition that reopens it. Add what you learned but did not pursue.

## When to run a cycle, and what it costs

Run one when ten new runs have a rating, when a rating is 2 or lower, when a plan was not carried out, or when a new Claude Code or Codex release breaks `make test` or a live call. Otherwise wait at least two weeks, so that the field checks have runs to count.

Collecting is free. A fix to helper code takes about 5 Codex calls. A change to wording adds 2 calls per sample task for each eval run: with four tasks, 8 for a baseline, 8 for the candidate and 8 for a rewrite. Expect 20 to 35 calls and one to three hours, mostly waiting. The owner spends about 15 minutes: the "go", the blind verdicts and the merge.
````

**First entries for `IDEAS.md`** (each needs evidence from runs before it becomes a cycle):

- open: review small plans at `high`. Check in review mode whether `high` still catches the planted conflict, and how many minutes it saves.
- open: a skill's `effort` lasts "for the rest of the current turn" [skills]. With a session effort other than `high`, the first turn and the later turns differ, and `SKILL.md:31-33` can then change the author in the middle of a run. Check on one live run who wrote each version.
- open: `SHOGUN_PLANNER=inherit`, and a progress stream for drafts. Decide from the collected share of runs with external drafts.
- open: raw Markdown sections instead of JSON-escaped documents in the prompt (`shogun.py:830-832`).
- watch: `--bare` "will become the default for `-p` in a future release" and does not use the subscription login [headless]. Drafts and the kit will then need an explicit mode.
- rejected in advance: the fresh reader as a gate inside the product. It would turn the kit's independent measure into a target. Reopen when the kit has a second measure.
- small: a `list` command, CI on Python 3.9, the stale planner request, `TOOL_ITEMS`.

## Sources

- [skills] https://code.claude.com/docs/en/skills (frontmatter `effort`, `${CLAUDE_EFFORT}`, skill content after compaction)
- [headless] https://code.claude.com/docs/en/headless (what `claude -p` loads, bare mode and login, Manual mode denials, `permission_denials`)
- [cli] https://code.claude.com/docs/en/cli-reference (`--tools`, `--disallowedTools`, `--safe-mode`)
- [env] https://code.claude.com/docs/en/env-vars (`CLAUDE_EFFORT`, `CLAUDE_CODE_SAFE_MODE`, `CLAUDE_CODE_EFFORT_LEVEL`)
- [debug] https://code.claude.com/docs/en/debug-your-config (what safe mode turns off)
- Permission modes: https://code.claude.com/docs/en/permission-modes (the mode a `-p` run starts in)
- Local checks without model calls: `claude --help` (Claude Code 2.1.337, whose result schema contains `permission_denials`) and `codex exec --help` (codex-cli 0.171.0-alpha.13.2).
