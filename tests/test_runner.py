import sys

from errorjournal import db, runner


def script(tmp_path, body):
    p = tmp_path / "hw.py"
    p.write_text(body)
    return str(p)


def test_clean_run_is_logged_and_returns_zero(tmp_path):
    code = runner.run_and_log([sys.executable, script(tmp_path, "print('hi')")])
    assert code == 0
    [row] = db.recent_runs(5)
    assert row["exit_code"] == 0
    assert row["error_type"] is None


def test_failure_is_parsed_and_exit_code_is_preserved(tmp_path, capsys):
    code = runner.run_and_log([sys.executable, script(tmp_path, "xs = [1]\nprint(xs[5])\n")])
    assert code == 1
    assert "IndexError" in capsys.readouterr().err  # still shown live
    assert db.recent_runs(1)[0]["error_type"] == "IndexError"


def test_explicit_exit_code_is_preserved(tmp_path):
    assert runner.run_and_log([sys.executable, "-c", "import sys; sys.exit(3)"]) == 3


def test_missing_command_returns_127_and_is_logged():
    assert runner.run_and_log(["definitely-not-a-real-command"]) == 127
    assert db.recent_runs(1)[0]["exit_code"] == 127


def test_logging_failure_never_breaks_the_run(tmp_path, monkeypatch, capsys):
    def boom(**kwargs):
        raise RuntimeError("disk full")

    monkeypatch.setattr(db, "record_run", boom)
    code = runner.run_and_log([sys.executable, "-c", "import sys; sys.exit(2)"])
    assert code == 2
    assert "could not log this run" in capsys.readouterr().err


def test_guess_target_skips_program_name_and_flags(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "hw.py").write_text("pass")
    (tmp_path / "Main.java").write_text("class Main {}")
    assert runner.guess_target_file(["python", "-u", "hw.py"]).endswith("hw.py")
    assert runner.guess_target_file(["javac", "Main.java"]).endswith("Main.java")
    assert runner.guess_target_file(["java", "Main"]).endswith("Main.java")
    assert runner.guess_target_file(["python", "-c", "print(1)"]) is None
