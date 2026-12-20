"""SQLite storage for runs and the errors parsed out of them."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from errorjournal.parsers import ParsedError

SCHEMA = """
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    started_at TEXT NOT NULL,
    command TEXT NOT NULL,
    target_file TEXT,
    exit_code INTEGER NOT NULL,
    duration_ms INTEGER NOT NULL,
    stderr TEXT
);
CREATE TABLE IF NOT EXISTS errors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    run_id INTEGER NOT NULL REFERENCES runs(id),
    language TEXT NOT NULL,
    error_type TEXT NOT NULL,
    message TEXT NOT NULL DEFAULT '',
    file TEXT,
    line INTEGER
);
CREATE INDEX IF NOT EXISTS idx_errors_run ON errors(run_id);
CREATE INDEX IF NOT EXISTS idx_runs_target ON runs(target_file, id);
"""


def get_db_path() -> Path:
    """Returns the database file path, which allows for env overrides"""
    env_path = os.environ.get("EJ_DB")
    if env_path:
        db_path = Path(env_path)
    else:
        db_path = Path.home() / ".errorjournal" / "journal.db"
    db_path.parent.mkdir(parents=True, exist_ok=True)
    return db_path


def get_connection() -> sqlite3.Connection:
    """Open the database, creating tables on first use. Caller closes it."""
    conn = sqlite3.connect(get_db_path())
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    conn.executescript(SCHEMA)
    return conn


def _insert_errors(conn, run_id: int, errors: list[ParsedError]) -> None:
    conn.executemany(
        "INSERT INTO errors (run_id, language, error_type, message, file, line) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        [(run_id, e.language, e.error_type, e.message, e.file, e.line) for e in errors],
    )


def record_run(
    started_at: str,
    command: str,
    target_file: str | None,
    exit_code: int,
    duration_ms: int,
    stderr: str,
    errors: list[ParsedError],
) -> int:
    """Store one run and its parsed errors in a single transaction. Returns the run id."""
    conn = get_connection()
    with closing(conn), conn:
        cur = conn.execute(
            "INSERT INTO runs (started_at, command, target_file, exit_code, duration_ms, stderr) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (started_at, command, target_file, exit_code, duration_ms, stderr),
        )
        run_id = cur.lastrowid
        _insert_errors(conn, run_id, errors)
    return run_id


def recent_runs(limit: int) -> list[sqlite3.Row]:
    """Most recent runs, each with the type of its first parsed error (or NULL)."""
    query = """
        SELECT r.id, r.started_at, r.command, r.exit_code, r.duration_ms,
               (SELECT e.error_type FROM errors e WHERE e.run_id = r.id ORDER BY e.id LIMIT 1)
                   AS error_type
        FROM runs r ORDER BY r.id DESC LIMIT ?
    """
    conn = get_connection()
    with closing(conn):
        return conn.execute(query, (limit,)).fetchall()


def reparse_unparsed_runs(parse) -> tuple[int, int]:
    """Parse failed runs that have no errors stored yet (e.g. runs logged before parsers
    existed). `parse` maps stderr text to a list of ParsedError.
    Returns (runs_parsed, errors_found)."""
    conn = get_connection()
    runs_parsed = errors_found = 0
    with closing(conn), conn:
        rows = conn.execute(
            "SELECT id, stderr FROM runs WHERE exit_code != 0 "
            "AND NOT EXISTS (SELECT 1 FROM errors e WHERE e.run_id = runs.id)"
        ).fetchall()
        for row in rows:
            found = parse(row["stderr"] or "")
            if found:
                _insert_errors(conn, row["id"], found)
                runs_parsed += 1
                errors_found += len(found)
    return runs_parsed, errors_found
