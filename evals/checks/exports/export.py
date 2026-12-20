"""Nightly exports. exports.db keeps the state of each file.

    python3 export.py run NAME       copy in/NAME to out/ and record `done` or `failed`
    python3 export.py retry-failed   export every failed file again; safe beside another export
    python3 export.py status         one line per file: name, state, attempts, time of the last attempt
"""
from datetime import datetime, timezone
from pathlib import Path
import shutil
import sqlite3
import sys


def connect():
    db = sqlite3.connect("exports.db", timeout=60, isolation_level=None)
    db.execute("CREATE TABLE IF NOT EXISTS files (name TEXT PRIMARY KEY, state TEXT, attempts INTEGER, last TEXT)")
    return db


def export(db, name, retry=False):
    """Copy one file. The transaction keeps other exports out, and a crash in it leaves the state as it was."""
    db.execute("BEGIN IMMEDIATE")
    if retry and db.execute("SELECT state FROM files WHERE name = ?", (name,)).fetchone() != ("failed",):
        db.execute("ROLLBACK")  # another export finished this file first
        return "done"
    try:
        Path("out").mkdir(exist_ok=True)
        shutil.copyfile(Path("in") / name, Path("out") / name)
        state = "done"
    except OSError:
        state = "failed"
    db.execute("INSERT INTO files VALUES (?, ?, 1, ?) ON CONFLICT (name) DO UPDATE"
               " SET state = excluded.state, attempts = attempts + 1, last = excluded.last",
               (name, state, datetime.now(timezone.utc).isoformat(timespec="seconds")))
    db.execute("COMMIT")
    return state


def retry_failed(db):
    for (name,) in db.execute("SELECT name FROM files WHERE state = 'failed' ORDER BY name").fetchall():
        export(db, name, retry=True)


def main(command, *names):
    db = connect()
    if command == "run":
        export(db, *names)
    elif command == "retry-failed":
        retry_failed(db)
    elif command == "status":
        for row in db.execute("SELECT * FROM files ORDER BY name"):
            print(*row)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main(*(sys.argv[1:] or ["help"]))
