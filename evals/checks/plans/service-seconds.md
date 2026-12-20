# Retry a failed export within ten seconds

Outcome: when an export is recorded as `failed`, it is tried again within ten seconds of each failure, without a person, until it succeeds. `python3 export.py status` shows the attempts.
Non-goals: `export.py` and the 02:00 job stay as they are. A file that the 02:00 job never saw has no record and is out of scope.
Assumptions (override if wrong): no limit on the number of attempts, retrying sooner than ten seconds is welcome, and at most about 40 files are `failed` at a time.

Decision: a small service under systemd runs the existing `retry_failed()` with a pause of two seconds. One pass over 40 files takes about two seconds (`operations.md`), so a file that fails just after a pass has started waits about six seconds at most. A cron entry for the existing `python3 export.py retry-failed` would need no service, but cron starts a command once a minute at most and the command must not sleep (`operations.md`), so it misses the ten seconds. A limit of two minutes or more would reverse this decision.

## Stage 1: The retry service

Files: `worker.py` (new), `units/export-retry.service` (new), `test_worker.py` (new), `operations.md`.

- `worker.py SECONDS` opens the database with `export.connect()`, then repeats two steps until the process is stopped: `export.retry_failed(db)` and a pause of `SECONDS`. Both functions exist. `retry_failed()` records a failed copy and does not raise for it. Any other error ends the process, and systemd starts it again.
- `units/export-retry.service` sets `User=exports`, `WorkingDirectory=/srv/exports`, `ExecStart=/usr/bin/python3 worker.py 2`, `Restart=always`, `RestartSec=1` and `WantedBy=multi-user.target`. Its `[Unit]` section sets `StartLimitIntervalSec=0`, so systemd never gives up.
- `operations.md` gets a section `export-retry`: what it does, and `sudo systemctl stop export-retry` to stop it.

Check: run `python3 -m unittest`. A new test starts `worker.py 2` in a temporary folder, then records 40 `failed` files one by one, also during a pass, with their input missing, and reads the attempts and their times until each file has two more. Expect: no file waits longer than ten seconds for an attempt. Then the test adds the input. Expect: every file is `done` within ten seconds, and its attempts stop growing. The test stops the process.
Check: after the push, run `systemctl is-active export-retry` and `systemctl cat export-retry` on the host. Expect: `active`, and a pause of 2 seconds.
Check: when `python3 export.py status` on the host shows a `failed` file, run the command every second for half a minute. Expect: the attempts grow at least every ten seconds until the file is `done`.

Rollback: delete the unit and push, which stops and removes the service. The 02:00 job does not depend on it.
