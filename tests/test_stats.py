from contextlib import closing

from errorjournal import db, stats
from errorjournal.parsers import ParsedError


def fail(t, error_type=None, target="/p/a.py"):
    errs = [ParsedError("python", error_type)] if error_type else []
    return db.record_run(f"2026-12-20T{t}-05:00", "python a.py", target, 1, 10, "", errs)


def ok(t, target="/p/a.py"):
    return db.record_run(f"2026-12-20T{t}-05:00", "python a.py", target, 0, 10, "", [])


def episodes():
    with closing(db.get_connection()) as conn:
        return stats.fix_episodes(conn)


def test_episode_runs_from_first_failure_to_next_clean_run():
    fail("10:00:00", "IndexError")
    fail("10:02:00")            # still broken: same episode
    ok("10:05:00")
    [ep] = episodes()
    assert ep.error_types == ("IndexError",)
    assert ep.seconds == 300


def test_separate_failures_make_separate_episodes():
    fail("10:00:00", "IndexError")
    ok("10:05:00")
    fail("11:00:00", "KeyError")
    ok("11:01:00")
    assert [e.seconds for e in episodes()] == [300, 60]


def test_unfixed_failure_is_unresolved():
    fail("12:00:00", "TypeError", target="/p/b.py")
    [ep] = episodes()
    assert ep.fixed_at is None and ep.seconds is None


def test_files_are_tracked_independently():
    fail("10:00:00", "IndexError", target="/p/a.py")
    ok("10:01:00", target="/p/b.py")    # a clean run of a different file fixes nothing
    ok("10:10:00", target="/p/a.py")
    [ep] = episodes()
    assert ep.seconds == 600


def test_runs_without_a_target_file_are_ignored():
    fail("10:00:00", "IndexError", target=None)
    assert episodes() == []


def test_clean_run_before_any_failure_is_not_an_episode():
    ok("09:00:00")
    assert episodes() == []


def test_unparsed_failure_is_labelled_unclassified():
    fail("10:00:00")
    ok("10:01:00")
    assert episodes()[0].error_types == ("Unclassified",)


def test_average_fix_time_by_type():
    fail("10:00:00", "IndexError"); ok("10:05:00")
    fail("11:00:00", "IndexError"); ok("11:03:00")
    fail("12:00:00", "KeyError");   ok("12:01:00")
    fail("13:00:00", "TypeError", target="/p/z.py")   # unresolved: excluded
    result = stats.avg_fix_time_by_type(episodes())
    assert result == [("IndexError", 2, 240.0), ("KeyError", 1, 60.0)]


def test_top_errors_and_run_counts():
    fail("10:00:00", "IndexError"); fail("10:01:00", "IndexError"); fail("10:02:00", "KeyError")
    ok("10:03:00")
    with closing(db.get_connection()) as conn:
        assert stats.top_errors(conn)[0] == ("IndexError", "python", 2)
        assert stats.run_counts(conn) == (4, 3)


def test_format_duration():
    assert stats.format_duration(45) == "45s"
    assert stats.format_duration(662) == "11m 2s"
    assert stats.format_duration(3900) == "1h 5m"
