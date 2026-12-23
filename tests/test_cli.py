import sys

import pytest
from typer.testing import CliRunner

from errorjournal.cli import app, main

runner = CliRunner()


def test_run_passes_exit_code_through():
    result = runner.invoke(app, ["run", sys.executable, "-c", "import sys; sys.exit(3)"])
    assert result.exit_code == 3


def test_log_with_no_runs():
    assert "No runs yet" in runner.invoke(app, ["log"]).output


def test_log_shows_error_type_after_a_failed_run():
    runner.invoke(app, ["run", sys.executable, "-c", "[1][5]"])
    out = runner.invoke(app, ["log"]).output
    assert "ERR" in out and "IndexError" in out


def test_stats_with_no_runs():
    assert "No runs yet" in runner.invoke(app, ["stats"]).output


def test_stats_reports_counts_and_fix_times(tmp_path):
    script = tmp_path / "t.py"
    script.write_text("[1][5]\n")
    runner.invoke(app, ["run", sys.executable, str(script)])
    script.write_text("print('fixed')\n")
    runner.invoke(app, ["run", sys.executable, str(script)])
    out = runner.invoke(app, ["stats"]).output
    assert "2 total, 1 failed" in out
    assert "IndexError" in out
    assert "1 fix " in out


def test_main_treats_unknown_first_word_as_a_program(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ej", sys.executable, "-c", "pass"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 0
    assert sys.argv[1] == "run"


def test_main_keeps_real_subcommands(monkeypatch):
    monkeypatch.setattr(sys, "argv", ["ej", "log"])
    with pytest.raises(SystemExit):
        main()
    assert sys.argv[1] == "log"


def test_version_flag():
    result = runner.invoke(app, ["--version"])
    assert result.exit_code == 0
    assert result.output.startswith("ej ")
