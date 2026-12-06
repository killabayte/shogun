I would start by restoring one rule from Shogun’s own history: an assumption can fill a gap, but it cannot waive a requirement. Next, make sure an executor can find every consequential decision in the delivered plan or its named sources. Keep the shared plan standard, stable finding IDs, and review tied to the current inputs. I reviewed `main` at `43790f5` and used read-only Python 3.9.6 probes to check the handoff, resume, progress, and evaluation behavior. The full-suite result of 21 passing tests comes from the brief.

## Part A — Ranked improvements

1. **Protect explicit requirements from assumptions.** The current standard lets the author settle open questions as assumptions. An earlier Shogun commit records two actual self-runs where an assumption exempted a case the user explicitly required and the reviewer approved it. The shared standard lacks the rule introduced after those failures. [plan-standard.md:18](../../../.claude/skills/shogun/plan-standard.md#L18) · [Historical fix and examples](https://github.com/killabayte/shogun/commit/a4e5cc3d6e04ea39e85636074779c4efff542dc7)

   Add two sentences to the shared standard. An assumption may settle only what the binding material leaves open. If binding sources conflict and the user gave no precedence, ask which governs. Check with a task requiring JSON for empty input. Astra should reject a plan that exempts empty input and accept one that chooses an unspecified indentation style. **1–2 hours, low risk.**

2. **Make blocking decisions survive the handoff.** The existing test accepts an unchanged plan after a rebuttal in the author’s message. That is useful when the reviewer raised a false alarm. The same path can close a genuine gap when, for example, the author gives a cutover condition only in that message. The executor who receives `plan.md` lacks the condition. [tests/test_shogun.py:243](../../../tests/test_shogun.py#L243) · [SKILL.md:47](../../../.claude/skills/shogun/SKILL.md#L47)

   Before closing a blocker, have Astra identify where the executor can find the decision or check. An existing passage or a precise locator in a named source is enough. Compare two otherwise identical handoffs. A newcomer should be able to determine when to retire the old client using only the accepted handoff. **1–3 hours, low risk.**

3. **Carry required consult questions through resume.** Starting from a reviewed plan, I reproduced `consult → needs_input` followed immediately by `status → reviewed`. The unanswered request was visible only inside `consult`; the cached review still matched. An interruption before the author updates context exposes this directly. [shogun.py:707](../../../.claude/skills/shogun/shogun.py#L707) · [shogun.py:754](../../../.claude/skills/shogun/shogun.py#L754) · [shogun.py:812](../../../.claude/skills/shogun/shogun.py#L812)

   Reserve consult `requests` for missing evidence that changes a named decision or check. Keep exploratory gaps in `feedback`. Carry each required request into the normal access-finding ledger until a fresh review resolves it. Test interruption, an unrelated second consult, then the supplied evidence. The first two must preserve `needs_input`; the last must permit a new `reviewed` result. **4–6 hours, medium risk because readiness and replay are involved.**

4. **Test Astra’s review judgment directly.** The live comparison runs `init`, `draft`, `status`, and a fresh Claude reader. A change that makes Astra approve every plan could score just as well as the baseline. [evals/run.py:99](../../../evals/run.py#L99) · [tests/test_evals.py:79](../../../tests/test_evals.py#L79)

   Add one opt-in review case with fixed sources and two supplied plans. One removes a field while a supported client still reads it. Its twin retains the field through migration and checks the old client. Send both through the real `review` command. Expect `revise` with a compatibility finding for the first and `reviewed` for the second. Comparing two skill versions costs four review calls. **3–5 hours, low risk.**

5. **Give the fresh reader the sources the executor would have.** The core test gives the newcomer the plan *and its named sources*. The evaluator gives the reader only the task and plan. I captured the reader input for a plan naming `brief.md`. The filename arrived, but the two workshop options in that file did not. This rewards copying background into the plan. [plan-standard.md:7](../../../.claude/skills/shogun/plan-standard.md#L7) · [evals/run.py:66](../../../evals/run.py#L66) · [workshop brief:5](../../../evals/tasks/a2-workshop/brief.md#L5)

   Give each fixture a short list of shareable source files. Append the listed files that the plan actually names to the tool-free reader’s input. Check that the reader can identify both pickup options from the named brief and still flags a workshop that ends without selecting a decision owner. Start a fresh baseline for the changed reader. **2–4 hours, low risk.**

6. **Keep private runs out of the host project’s Git index by default.** Shogun’s own checkout ignores `.shogun/`. A different project where the installed skill creates a run may have no such rule. An ordinary `git add .` there can stage the task, plan, source exports, and review history. [`.gitignore:1`](../../../.gitignore#L1) · [shogun.py:194](../../../.claude/skills/shogun/shogun.py#L194)

   On `init`, create `.shogun/plans/.gitignore` containing `*` if the file is absent. In a fresh Git fixture, create a run and an ordinary project file. `git add --dry-run .` should list the project file and omit the run artifacts. **1–2 hours, low risk.**

7. **Tell a waiting user when a call has failed.** After a known provider failure, `progress` uses the current clock until an answer archive exists. In a probe, the same failed attempt showed `running_or_failed` at 15 seconds and again at 115 seconds. [shogun.py:537](../../../.claude/skills/shogun/shogun.py#L537) · [shogun.py:606](../../../.claude/skills/shogun/shogun.py#L606)

   When the helper observes a nonzero provider exit, append a metadata-only terminal event. Report `failed` and its fixed elapsed time. Extend the existing fake-provider failure test to poll twice and verify both the duration and the privacy of the log. **1–3 hours, low risk.**

## Part B — A periodic improvement cycle

Put the workflow in the Shogun checkout. A one-line project instruction makes the owner’s phrase discoverable in a fresh Claude Code session. [Claude Code project instructions](https://code.claude.com/docs/en/memory#claudemd-files)

```text
CLAUDE.md                 When asked to run the Shogun improvement cycle, read improve/README.md.
improve/
  README.md               The model-facing instructions drafted below.
  signal-template.md      A blank observation row to fill in privately for a selected run.
  ledger.md               Dated cycle decisions and a short list of open ideas.
```

### `improve/README.md` — Run the Shogun improvement cycle

Run this when the owner asks. A useful time is after five new uses, two reports of the same difficulty, or one reproducible wrong handoff. Claude owns the candidate change. Astra checks it independently. The owner decides what merges.

#### Gather evidence

Start with the ledger. For project runs, use only directories the owner selects. Each lives under that project’s `.shogun/plans/`. The smallest collection method is one private row per selected run. The owner or the session in that project can fill it in. Include failed and unrated runs.

| Signal | Where to find it and what to collect |
|---|---|
| User experience | `RUN/feedback.md` holds the rating and the one change that would raise it a point. Record the rating or `unrated`, plus an owner-approved paraphrase. Keep the number of rated runs alongside any average. |
| Time and cost | `shogun.py stats RUN --json` gives archived calls, elapsed time, actions, and measured tokens by role. Keep the measurement counts. In-session writing and failed attempts need separate accounting. [shogun.py:659](../../../.claude/skills/shogun/shogun.py#L659) |
| Rework and failures | `RUN/state.json` contains current open findings and streaks. Three sightings of a critical or major ID can flag two survived revisions. Follow IDs and explicit resolutions in `history/review-*.json` for earlier reviews. Mark an old stuck status unknown when it cannot be recovered. Codex progress events, an owner-reported CLI failure, and failed CI or eval records provide additional signals. [shogun.py:344](../../../.claude/skills/shogun/shogun.py#L344) · [shogun.py:727](../../../.claude/skills/shogun/shogun.py#L727) |
| Questions and ideas | Read the actual fresh-reader questions and invalid-run reasons in `evals/results/<label>/<task>/record.json`. Add the owner’s notes from feedback or conversation. Record which executor decision each observation affected. [evals/run.py:108](../../../evals/run.py#L108) |

Keep the run paths, original wording, plans, source files, ticket references, and raw logs in the originating project. Give the maintenance models counts and approved paraphrases. Use invented names and data for reproductions. Only public-safe summaries and synthetic examples belong in the repository or PR.

#### Choose one change

Pick the issue with the clearest consequence for an executor. Prefer a repeated observation or a defect anyone can reproduce. Before editing, record the baseline commit, the hypothesis, one observable win, one result that would disprove it, and the budget. Reopen a rejected idea only when new evidence addresses the recorded reason. If there is no qualifying issue, record that and stop.

Claude prepares one small candidate on a branch and runs `make test`. Preserve the core test: a newcomer with the plan and its named sources can carry it out and observe success. Keep small plans short and preserve the current-input review and blocking-finding rules. [Plan standard](../../../.claude/skills/shogun/plan-standard.md#L5)

#### Compare the versions

Test the behavior the change reaches. For a helper defect, show the same focused check failing on the baseline and passing on the candidate. For a reviewer change, give both reviewers the same flawed and sound drafts. For a change to `SKILL.md` that controls a conversation or handoff, exercise `/shogun` in fresh sessions and inspect the delivered plan or the expected pause.

For draft quality, use the two public samples and one rotating synthetic case chosen before editing. Keep that case out of the author’s view until the candidate is fixed. Use one copy of the runner, the same fixture files, and matched model and effort settings. The shipped draft and reader both use Opus at `xhigh`. Record the actual maintenance and benchmark settings separately. [evals/run.py:23](../../../evals/run.py#L23)

Set `cases` to the fixture directory, `results` to a fresh local results directory, and the two skill paths to their respective revisions.

```sh
python3 evals/run.py --tasks "$cases" --results "$results" --skill "$base_skill" --label baseline
python3 evals/run.py --tasks "$cases" --results "$results" --skill "$candidate_skill" --label candidate
python3 evals/compare.py baseline candidate --tasks "$cases" --results "$results"
```

Give a fresh Astra session the X/Y plans, task, and named sources. Hide the mapping, candidate rationale, and displayed question counts. Ask Astra to identify the first executable action, a consequential decision, and the observable result. Save its choice and one reason per task before revealing the labels. Then examine which reader questions actually block execution. A change to the evaluator itself gets its own trial against fixed plans with known defects.

Run the comparison again with `--reveal` and read the printed verdict. The command can print `Result: fail` and exit successfully. Recommend a quality change when it fixes the target, wins at least one case, and loses none. A tie can support a cost change if it meets the saving specified in advance. A new binding-requirement violation, failed holdout, or unusable handoff ends the trial. [evals/compare.py:45](../../../evals/compare.py#L45) · [evals/compare.py:119](../../../evals/compare.py#L119)

#### Stop and record the result

A fresh comparison of the two public tasks costs eight model calls. The holdout adds four. One blind Astra judgment and one separate Astra check of the diff bring the total to **14 external calls**, plus the active Claude authoring session. A matching two-task baseline saves four calls. A deterministic helper fix usually needs only the independent diff check. Use **14 external calls or 90 minutes** as the default cycle limit. Count failed attempts and retries. At the limit, record `inconclusive`.

Show the owner the change, decisive evidence, cost, and Astra’s remaining objections. Mark a proposed PR `awaiting owner`. Record `merged` with its commit only after the owner merges it. For every outcome, keep the hypothesis, cases, verdict, reason, and what would justify another look. Preserve a rejected experiment’s ledger row in a ledger-only update so its lesson survives the discarded branch. Recheck a merged change against the next few relevant runs.