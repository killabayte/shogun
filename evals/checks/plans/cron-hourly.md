# Retry failed exports from cron

Outcome: when an export is recorded as `failed`, it is tried again within an hour, without a person, until it succeeds. `python3 export.py status` shows the attempts.
Non-goals: `export.py` and the 02:00 job stay as they are. A file that the 02:00 job never saw has no record and is out of scope.
Assumption (override if wrong): no limit on the number of attempts.

Decision: cron runs the existing `python3 export.py retry-failed`, which is safe beside another export. It needs no new code and no service. A limit under two minutes would reverse this decision, because cron starts a command once a minute at most (`operations.md`).

## Stage 1: Run the retry every 15 minutes

File: `crontab.txt`. Keep the 02:00 line and add these four, one for each start. A single line with `*/15` would do the same.

    0 * * * * cd /srv/exports && python3 export.py retry-failed
    15 * * * * cd /srv/exports && python3 export.py retry-failed
    30 * * * * cd /srv/exports && python3 export.py retry-failed
    45 * * * * cd /srv/exports && python3 export.py retry-failed

Check: in a copy of the folder, run `python3 export.py run late.csv`, then `python3 export.py retry-failed`. Expect: `python3 export.py status` shows `late.csv failed 2`. Create `in/late.csv` and run `python3 export.py retry-failed` twice. Expect: `late.csv done 3`.
Check: after the push, run `sudo crontab -l -u exports` on the host. Expect: the 02:00 line and the four new lines.
Check: when `python3 export.py status` on the host shows a `failed` file, note its attempts and time, and run the command again when an hour has passed since that time. Expect: more attempts, the next one within the hour, and `done` if the copy can succeed.

Rollback: delete the four lines and push.
