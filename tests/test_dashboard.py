import json
import re
from contextlib import closing
from datetime import datetime

from typer.testing import CliRunner

from errorjournal import dashboard, db
from errorjournal.cli import app
from errorjournal.parsers import ParsedError

runner = CliRunner()


def add(started, exit_code=0, error_type=None, target=None):
    errs = [ParsedError("python", error_type)] if error_type else []
    db.record_run(started, "python x.py", target, exit_code, 10, "", errs)


def dt(s):
    return datetime.fromisoformat(s)


def collect():
    with closing(db.get_connection()) as conn:
        return dashboard.collect(conn, now=dt("2026-12-21T09:00:00-05:00"))


# 2026-12-20 is a Sunday
def test_empty_database_gives_a_friendly_message():
    data = collect()
    assert data["totals"] == {"runs": 0, "failed": 0, "rate_pct": 0}
    assert data["insights"] == ["Run more code through ej to start seeing patterns."]
    assert data["by_day"]["labels"] == []


def test_totals_and_top_errors():
    add("2026-12-20T10:00:00-05:00", 1, "IndexError")
    add("2026-12-20T10:05:00-05:00", 1, "IndexError")
    add("2026-12-20T10:10:00-05:00", 1, "KeyError")
    add("2026-12-20T10:15:00-05:00", 0)
    data = collect()
    assert data["totals"] == {"runs": 4, "failed": 3, "rate_pct": 75}
    assert data["top_errors"] == {"labels": ["IndexError", "KeyError"], "counts": [2, 1]}


def test_days_are_filled_in_with_zeros():
    add("2026-12-18T10:00:00-05:00", 1, "IndexError")
    add("2026-12-20T10:00:00-05:00", 1, "IndexError")
    data = collect()
    assert data["by_day"]["labels"] == ["12-18", "12-19", "12-20"]
    assert data["by_day"]["counts"] == [1, 0, 1]


def test_hour_and_weekday_buckets():
    add("2026-12-20T22:00:00-05:00", 1, "IndexError")   # Sunday, 10pm
    add("2026-12-20T22:30:00-05:00", 0)
    data = collect()
    assert data["by_hour"]["runs"][22] == 2
    assert data["by_hour"]["failed"][22] == 1
    assert data["by_weekday"]["counts"][6] == 1          # Sunday


def test_insight_mostly_on_a_weekday():
    for day in ("2026-12-13", "2026-12-20", "2026-12-20"):       # all Sundays
        add(f"{day}T10:00:00-05:00", 1, "IndexError")
    add("2026-12-16T10:00:00-05:00", 1, "IndexError")            # one Wednesday
    assert "You've hit IndexError 4 times, mostly on Sundays." in collect()["insights"]


def test_insight_singular_and_no_weekday_claim_for_one_hit():
    add("2026-12-20T10:00:00-05:00", 1, "KeyError")
    assert "You've hit KeyError 1 time." in collect()["insights"]


def test_insight_time_to_fix():
    add("2026-12-20T10:00:00-05:00", 1, "IndexError", target="/p/a.py")
    add("2026-12-20T10:11:00-05:00", 0, target="/p/a.py")
    assert "Your average time-to-fix for IndexError is 11m 0s." in collect()["insights"]


def test_insight_before_8pm_comparison():
    # before 8pm: 5 runs, 1 failed (20%); after: 5 runs, 3 failed (60%) -> 67% lower
    for i in range(5):
        add(f"2026-12-20T1{i}:00:00-05:00", 1 if i == 0 else 0)
    for i, hhmm in enumerate(["20:00", "20:30", "21:00", "22:00", "23:00"]):
        add(f"2026-12-20T{hhmm}:00-05:00", 1 if i < 3 else 0)
    texts = collect()["insights"]
    assert "Your failure rate is 67% lower before 8pm (20% vs 60% after)." in texts


def test_no_time_comparison_without_enough_runs():
    add("2026-12-20T10:00:00-05:00", 1, "IndexError")
    add("2026-12-20T22:00:00-05:00", 0)
    assert not any("8pm" in t for t in collect()["insights"])


def test_data_contains_no_commands_paths_or_messages():
    db.record_run("2026-12-20T10:00:00-05:00", "python secret_project.py", "/home/me/secret_project.py",
                  1, 10, "boom", [ParsedError("python", "IndexError", "private message", "/home/me/secret_project.py", 3)])
    blob = json.dumps(collect())
    assert "secret_project" not in blob and "private message" not in blob


def test_rendered_html_embeds_valid_json_and_escapes_script_end():
    data = collect()
    data["insights"] = ["evil </script><script>alert(1)</script>"]
    html = dashboard.render_html(data)
    assert "</script><script>alert(1)" not in html
    payload = re.search(r"const DATA = (.*?);\n", html, re.S).group(1)
    assert json.loads(payload.replace("<\\/", "</"))["insights"] == data["insights"]


def test_dashboard_command_writes_file_without_opening_browser(tmp_path):
    add("2026-12-20T10:00:00-05:00", 1, "IndexError")
    out = tmp_path / "out" / "d.html"
    result = runner.invoke(app, ["dashboard", "--output", str(out), "--no-open"])
    assert result.exit_code == 0
    assert out.exists() and "Chart" in out.read_text(encoding="utf-8")
