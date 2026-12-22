from typer.testing import CliRunner

from errorjournal import db, tips
from errorjournal.cli import app
from errorjournal.parsers import ParsedError

runner = CliRunner()


def test_lookup_is_case_insensitive():
    assert tips.get_tip("indexerror") is tips.get_tip("IndexError")
    assert tips.get_tip("NotARealError") is None


def test_every_tip_is_complete():
    for name in tips.known_types():
        tip = tips.get_tip(name)
        assert tip.meaning and tip.causes and tip.fixes and tip.exercise and tip.hint, name


def test_render_includes_all_sections():
    out = tips.render("IndexError", tips.get_tip("IndexError"), count=6)
    assert "6 times" in out and "What it means" in out and "Practice" in out and "Hint:" in out


def test_render_unknown_type_falls_back_to_general_advice():
    out = tips.render("WeirdError", None)
    assert "Read the last line" in out


def test_cli_tips_for_a_named_error():
    result = runner.invoke(app, ["tips", "KeyError"])
    assert result.exit_code == 0 and "dictionary key" in result.output


def test_cli_tips_defaults_to_most_frequent_error():
    for t in ("KeyError", "IndexError", "IndexError"):
        db.record_run("2026-12-20T10:00:00-05:00", "x", None, 1, 1, "", [ParsedError("python", t)])
    out = runner.invoke(app, ["tips"]).output
    assert "IndexError" in out and "2 times" in out


def test_cli_tips_with_no_data():
    assert "No errors logged yet" in runner.invoke(app, ["tips"]).output
