# Retry failed exports automatically

Outcome: when an export is recorded as `failed`, it is tried again within an hour, without a person, until it succeeds. `python3 export.py status` shows the attempts.
Non-goals: `export.py` and the 02:00 job stay as they are. A file that the 02:00 job never saw has no record and is out of scope.
Assumption (override if wrong): no limit on the number of attempts.

Decision: a new service, `export-retry`, owns the retries. It runs all the time under systemd, which starts it again after a failure and after a restart of the host.

## Stage 1: The retry service

Files: `worker.py` (new), `units/export-retry.service` (new), `test_worker.py` (new), `operations.md`.

- `worker.py SECONDS` opens the database with `export.connect()`, then repeats two steps until the process is stopped: `export.retry_failed(db)` and a pause of `SECONDS`. Both functions exist.
- `units/export-retry.service` sets `User=exports`, `WorkingDirectory=/srv/exports`, `ExecStart=/usr/bin/python3 worker.py 1800`, `Restart=always` and `WantedBy=multi-user.target`.
- `operations.md` gets a section `export-retry`: what it does, and `sudo systemctl stop export-retry` to stop it.

Check: run `python3 -m unittest`. A new test starts `worker.py 1` in a temporary folder with one `failed` file whose input is still missing, waits for two more attempts, then adds the input. Expect: the file becomes `done` and its attempts stop growing. The test stops the process.
Check: after the push, run `systemctl is-active export-retry` and `systemctl cat export-retry` on the host. Expect: `active`, and a pause of 1800 seconds, which is half of the hour.
Check: when `python3 export.py status` on the host shows a `failed` file, note its attempts and time, and run the command again when an hour has passed since that time. Expect: more attempts, the next one within the hour, and `done` if the copy can succeed.

Rollback: delete the unit and push, which stops and removes the service. The 02:00 job does not depend on it.
