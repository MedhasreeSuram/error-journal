import sys
import webbrowser
from contextlib import closing
from datetime import datetime
from importlib import metadata
from pathlib import Path
from typing import Optional

import typer

from errorjournal import dashboard, db, stats, tips
from errorjournal.parsers import parse_errors
from errorjournal.runner import run_and_log

app = typer.Typer(add_completion=False, help="Error Journal: learn from your own mistakes.")

KNOWN_SUBCOMMANDS = {"run", "log", "stats", "reparse", "dashboard", "tips"}


def _version_callback(value: bool):
    if value:
        try:
            version = metadata.version("errorjournal")
        except metadata.PackageNotFoundError:
            version = "unknown"
        print(f"ej {version}")
        raise typer.Exit()


@app.callback()
def _root(
    version: bool = typer.Option(
        False, "--version", callback=_version_callback, is_eager=True, help="Show the version and exit."
    ),
):
    pass


@app.command("run", context_settings={"allow_extra_args": True, "ignore_unknown_options": True})
def run_command(ctx: typer.Context):
    """Run a command and log it. `ej python hw.py` is shorthand for `ej run python hw.py`."""
    if not ctx.args:
        print("Error: No command provided to ej.", file=sys.stderr)
        raise typer.Exit(code=1)
    raise typer.Exit(code=run_and_log(ctx.args))


@app.command("log")
def log_command(limit: int = typer.Option(20, "--limit", "-n", help="Number of runs to show")):
    """Show recent runs."""
    runs = db.recent_runs(limit)
    if not runs:
        print("No runs yet.")
        return
    for r in runs:
        when = datetime.fromisoformat(r["started_at"]).strftime("%m-%d %H:%M")
        status = "OK " if r["exit_code"] == 0 else "ERR"
        label = r["error_type"] or "-"
        print(f"{r['id']:>4}  {when}  {status}  {label:<28} {r['duration_ms']:>7}ms  {r['command']}")


@app.command("stats")
def stats_command():
    """Your most common errors and how long they take to fix."""
    s = stats.summary()
    if s["total"] == 0:
        print("No runs yet. Try: ej python your_script.py")
        return
    pct = round(100 * s["failed"] / s["total"])
    print(f"Runs: {s['total']} total, {s['failed']} failed ({pct}%)\n")

    print("Most common errors")
    if not s["top_errors"]:
        print("  none parsed yet (try: ej reparse)")
    for error_type, language, n in s["top_errors"]:
        print(f"  {error_type:<28} {language:<7} {n:>4}")

    print("\nTime to fix (first failure -> next clean run of the same file)")
    if not s["fix_times"]:
        print("  no fixed errors yet")
    for error_type, n, avg in s["fix_times"]:
        noun = "fix" if n == 1 else "fixes"
        print(f"  {error_type:<28} {n:>3} {noun:<5}  avg {stats.format_duration(avg)}")
    if s["unresolved"]:
        print(f"\n{s['unresolved']} file(s) still failing with no clean run since.")


@app.command("reparse")
def reparse_command():
    """Parse failed runs that were logged before error parsing existed."""
    runs, found = db.reparse_unparsed_runs(parse_errors)
    print(f"Parsed {runs} run(s), found {found} error(s).")


@app.command("dashboard")
def dashboard_command(
    output: Optional[Path] = typer.Option(None, "--output", "-o", help="Where to write the HTML file"),
    open_browser: bool = typer.Option(True, "--open/--no-open", help="Open it in your browser"),
):
    """Build an HTML dashboard of your error history."""
    path = dashboard.write_dashboard(output)
    print(f"Dashboard written to {path}")
    if open_browser:
        webbrowser.open(path.resolve().as_uri())


@app.command("tips")
def tips_command(
    error_type: Optional[str] = typer.Argument(None, help="e.g. IndexError (default: your most frequent)"),
):
    """Hints and a practice snippet for an error type."""
    count = None
    if error_type is None:
        conn = db.get_connection()
        with closing(conn):
            top = stats.top_errors(conn, 1)
        if not top:
            print("No errors logged yet. Run some code through ej, or try: ej tips IndexError")
            return
        error_type, _, count = top[0]
    print(tips.render(error_type, tips.get_tip(error_type), count))


def main():
    # `ej python hw.py` means "run it": anything that isn't a subcommand or a flag.
    args = sys.argv[1:]
    if args and args[0] not in KNOWN_SUBCOMMANDS and not args[0].startswith("-"):
        sys.argv.insert(1, "run")
    app()


if __name__ == "__main__":
    main()
