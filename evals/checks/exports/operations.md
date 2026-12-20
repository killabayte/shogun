# Operations

- One Linux host runs the exports as the user `exports` from `/srv/exports`. A push to `main` updates that folder.
- **cron** runs `crontab.txt`. A push to `main` installs it. The shortest interval is one minute, and a command must not sleep or stay in the background. Work that has to run more often needs a service.
- **systemd** runs long-lived services. Put the unit in `units/`. A push to `main` installs the unit, enables it at boot, starts it and restarts it when its files change. A push that deletes the unit stops and removes the service. The host sends an alert when a service fails.
- Each service needs a section in this file that says what it does and how to stop it. The team answers its alerts day and night.
- About 40 input files a night arrive in `in/` over a network share. One export takes about 50 milliseconds. The share fails for a few seconds several times a night, and reading from it then returns an error at once.
