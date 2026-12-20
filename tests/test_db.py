from contextlib import closing

from errorjournal import db
from errorjournal.parsers import ParsedError, parse_errors


def add_run(exit_code=0, errors=(), stderr="", target=None, started="2026-12-20T10:00:00-05:00"):
    return db.record_run(started, "python x.py", target, exit_code, 50, stderr, list(errors))


def test_record_run_stores_errors_with_the_run():
    run_id = add_run(1, [ParsedError("python", "IndexError", "oops", "x.py", 3)])
    [row] = db.recent_runs(5)
    assert row["id"] == run_id
    assert row["error_type"] == "IndexError"
    assert row["exit_code"] == 1


def test_recent_runs_newest_first_and_limited():
    for _ in range(3):
        add_run()
    runs = db.recent_runs(2)
    assert len(runs) == 2
    assert runs[0]["id"] > runs[1]["id"]


def test_clean_run_has_no_error_type():
    add_run(0)
    assert db.recent_runs(1)[0]["error_type"] is None


def test_reparse_fills_in_old_failed_runs_only():
    stderr = 'Traceback (most recent call last):\n  File "x.py", line 1, in <module>\nKeyError: 1\n'
    add_run(1, stderr=stderr)            # failed, never parsed
    add_run(0)                           # clean: skipped
    add_run(1, [ParsedError("python", "KeyError")], stderr=stderr)  # already parsed: skipped
    runs, found = db.reparse_unparsed_runs(parse_errors)
    assert (runs, found) == (1, 1)
    # running it again finds nothing new
    assert db.reparse_unparsed_runs(parse_errors) == (0, 0)


def test_errors_are_removed_atomically_with_a_failed_insert(monkeypatch):
    # a run whose errors fail to insert must not leave a half-written run behind
    bad = [ParsedError("python", None)]  # error_type NOT NULL -> IntegrityError
    try:
        add_run(1, bad)
    except Exception:
        pass
    with closing(db.get_connection()) as conn:
        assert conn.execute("SELECT COUNT(*) FROM runs").fetchone()[0] == 0
