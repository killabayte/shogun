NO-GO

1. **Where** — “Helper code | A test that fails on the baseline and passes on the candidate” and “The result is `pass`.” [improve/README.md:87](../../../improve/README.md#L87) · [Promotion rule](../../../improve/README.md#L113)

   **Problem** — I2, the proposed first cycle, can pass its Git privacy test and still have no route to promotion. Its prescribed proof produces no blind verdict. Running the comparison anyway can yield `user decision` for identical plans, which the rule accepts only for time or cost changes. [evals/compare.py:45](../../../evals/compare.py#L45)

   **Fix** — “Promote when the prediction holds, Astra clears the candidate diff, and the proof in the applicable table row passes. Apply the blind-verdict and plan-length conditions only to changes evaluated by comparing generated plans.”

2. **Where** — “Ask it with `consult` in the cycle’s run.” [improve/README.md:117](../../../improve/README.md#L117)

   **Problem** — `consult` runs from the original clone. The candidate is committed in another worktree. Without the two commit IDs, Astra can inspect an empty diff in the clean clone. After a rewrite, an identical question and unchanged run inputs can replay the previous answer. [shogun.py:783](../../../.claude/skills/shogun/shogun.py#L783) · [Consult cache](../../../.claude/skills/shogun/shogun.py#L835)

   **Fix** — “Put the full base and candidate commit IDs in the `consult` question. Ask Astra to inspect `git diff` between those two commits and identify the candidate SHA in its verdict. Repeat with the new SHA after a rewrite.”

3. **Where** — “the mapping file is out of reach” and “give it `judge.md` followed by the sheet.” [improve/README.md:103](../../../improve/README.md#L103)

   **Problem** — I generated a sheet in memory for a workshop plan naming `brief.md`. It showed the fresh reader’s question count and omitted the two pickup options in the brief. Astra therefore lacks evidence the executor would have. An empty working directory and a read-only shell also leave the mapping readable on an ordinary local installation. [evals/compare.py:64](../../../evals/compare.py#L64) · [Workshop brief](../../../evals/tasks/a2-workshop/brief.md#L5) · [Sandbox scope](../../../README.md#L67)

   **Fix** — Give the single judge the task, the X/Y plans, and the public fixture sources each plan names. Strip the displayed counts. Use a tool-free session or an environment that cannot read the checkout or labeled results. Copy the verdicts back into the original sheet for owner review and reveal.

4. **Where** — “Sample tasks whose names start with `h` are held out.” [improve/README.md:101](../../../improve/README.md#L101)

   **Problem** — The documented commands select only `a1-code` and `a2-workshop`. There is no held-out task, so a wording change can pass using only the two public examples. Adding a holdout later and rerunning the shown baseline command also stops when either public result already exists. [evals/run.py:136](../../../evals/run.py#L136)

   **Fix** — Select a rotating synthetic holdout before editing and keep it unseen by the author through the final rewrite. Pass the same `--tasks "$cases"` directory to both runs, comparison, and reveal. Skip valid baseline records, run only missing tasks with `--task`, and use a fresh label when fixture contents change.

5. **Where** — I5 proposes a mode that “loops `review` and `draft` for at most three reviews.” [improve/IDEAS.md:38](../../../improve/IDEAS.md#L38)

   **Problem** — If the author preserves compatibility in the first draft, a reviewer that approves every plan can pass. The fixed flawed/sound pair from round 1 disappears once this mode exists. Placing `expect.json` beside `task.md` also gives the drafter the answer key because the runner copies the entire fixture directory. [improve/README.md:89](../../../improve/README.md#L89) · [evals/run.py:94](../../../evals/run.py#L94)

   **Fix** — Keep the fixed pair as a permanent reviewer check. Use four fresh runs, one per plan and skill revision. Require `revise` with the old-client compatibility finding for the flawed plan and `reviewed` for its sound twin. Keep expected outcomes outside the copied fixture.

6. **Where** — “unless `~/.shogun/runs.log` lists the runs” and “Register `improve/private/cases.md`.” [improve/README.md:36](../../../improve/README.md#L36) · [Source registration](../../../improve/README.md#L59)

   **Problem** — I6 would index every run at `init`. Using that index in place of owner selection brings unrelated private projects into collection. At the other extreme, a first cycle based entirely on code evidence creates no case rows. The prescribed source file is then missing, and Shogun returns `needs_input`. [improve/IDEAS.md:45](../../../improve/IDEAS.md#L45) · [shogun.py:793](../../../.claude/skills/shogun/shogun.py#L793)

   **Fix** — “Use the index to locate owner-selected runs. Initialize the private case summary every cycle, including `0 selected runs` when applicable. Give `consult` counts and approved paraphrases. Keep identifiers used for the precommit check separate from that summary.”

7. **Where** — I2 says “When `init` creates `.shogun/`, write `.shogun/.gitignore` with `*`.” [improve/IDEAS.md:17](../../../improve/IDEAS.md#L17)

   **Problem** — Existing host projects already have `.shogun/plans/`. A creation-only fix leaves their next private run stageable, and the proposed fresh-repository test still passes. The helper explicitly supports an existing parent directory. [shogun.py:194](../../../.claude/skills/shogun/shogun.py#L194)

   **Fix** — “On every `init`, create `.shogun/plans/.gitignore` containing `*` if that file is absent. Preserve existing ignore rules. Test both a fresh host and one with an earlier untracked run. `git add --dry-run .` must omit the runs and still list an ordinary project file.”

8. **Where** — “Open a pull request … with … the ledger entry,” followed by “Add one entry,” with `merged` as the only successful status. [improve/README.md:125](../../../improve/README.md#L125) · [improve/LEDGER.md:6](../../../improve/LEDGER.md#L6)

   **Problem** — The PR needs the entry before the workflow writes it. An open candidate has no accurate status in the append-only ledger. If the owner closes the PR, its rejection record disappears from `main` along with the candidate.

   **Fix** — Prepare the records before opening the PR. Mark a proposed candidate `awaiting owner` and keep its idea open. At the next cycle, read the updated `main`, append the verified merge SHA, and mark the idea `accepted N`. If the owner closes the candidate, preserve the reason and reopening condition in a records-only PR based on `main`.