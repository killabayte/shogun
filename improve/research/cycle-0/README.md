# Cycle 0: expert review, 2026-12-06

Two independent experts reviewed Shogun at commit 43790f5: Fable 5.2 and Astra 6.2, both at maximum effort. In round 1 each proposed improvements and a design for the improvement cycle, without seeing the other's report. The lead architect merged the two into `IDEAS.md` (I1 to I10) and this folder. Rounds 2 to 4 checked the merged result and reported blocking findings only.

| Round | Brief | Fable | Astra |
| --- | --- | --- | --- |
| 1: independent review and cycle design | [BRIEF-R1.md](BRIEF-R1.md) | [r1-fable.md](r1-fable.md): 9 improvements, folder `improve/` | [r1-astra.md](r1-astra.md): 7 improvements, folder `improve/` |
| 2: check of the merged folder | [BRIEF-R2.md](BRIEF-R2.md) | [r2-fable.md](r2-fable.md): GO with changes, 7 findings | [r2-astra.md](r2-astra.md): NO-GO, 8 findings |
| 3: closure check | [BRIEF-R3.md](BRIEF-R3.md) | not run | [r3-astra.md](r3-astra.md): NO-GO, 10 of 15 closed, 5 new |
| 4: closure check | [BRIEF-R4.md](BRIEF-R4.md) | not run | [r4-astra.md](r4-astra.md): NO-GO, 5 of 10 closed, 3 new |

All findings of rounds 2 to 4 were applied. The fixes for round 4 were not checked again: each round found smaller edge cases than the one before, so the review stopped there. Testing the judge command in zsh found one more defect that no review had reported: `status` is a read-only variable in zsh, so the exit code is kept in `rc`.

Line numbers in rounds 2 to 4 refer to drafts of this folder before they were committed. Local paths were replaced with repository paths; nothing else was changed.
