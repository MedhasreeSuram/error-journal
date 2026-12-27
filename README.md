# Error Journal

[![CI](https://github.com/MedhasreeSuram/error-journal/actions/workflows/ci.yml/badge.svg)](https://github.com/MedhasreeSuram/error-journal/actions/workflows/ci.yml)

**Run your code through `ej` and learn from your own mistakes.**

Time trackers tell you how long you coded. Error Journal tells you what went wrong: it wraps your
normal commands, records every failure, classifies it, measures how long you took to fix it and
shows you your patterns.

> "You've hit IndexError 14 times, mostly on Sundays."
> "Your average time-to-fix for TypeError is 11m 0s."
> "Your failure rate is 30% lower before 8pm."

![Demo](https://raw.githubusercontent.com/MedhasreeSuram/error-journal/main/docs/demo.gif)
![Dashboard](https://raw.githubusercontent.com/MedhasreeSuram/error-journal/main/docs/dashboard1.png)
![Dashboard](https://raw.githubusercontent.com/MedhasreeSuram/error-journal/main/docs/dashboard2.png)

## Install

```bash
pip install errorjournal
```

This requires Python 3.10 or newer. The command is `ej`.

## Quick start

Put `ej` in front of any command you already run. It behaves exactly as before and logs the run.

```bash
ej python hw.py
ej javac Main.java
ej java Main
```

Then look at what it learned:

```bash
ej log          # recent runs, with the error type of each failure
ej stats        # most common errors and average time-to-fix
ej dashboard    # HTML dashboard with charts, opens in your browser
ej tips         # hints and a practice snippet for your most frequent error
```

## Commands

| Command | What it does |
|---|---|
| `ej <command...>` | Run a command and log it. Shorthand for `ej run <command...>` |
| `ej log [-n N]` | Show the last N runs (default 20) |
| `ej stats` | Failure rate, top errors, average time-to-fix per error type |
| `ej dashboard [-o FILE] [--no-open]` | Write a self-contained HTML dashboard |
| `ej tips [ERROR_TYPE]` | Causes, fixes and a practice snippet for an error |
| `ej reparse` | Classify failed runs that were logged before parsing existed |
| `ej --version` | Print the version |

If your program is literally named `log` or `stats`, use `ej run log`.

## What it recognizes

- **Python:** tracebacks of any exception type, `SyntaxError`/`IndentationError` and chained
  exceptions (it reports the last one). It points at your code, not library frames.
- **javac:** compile errors, grouped into categories such as `MissingSemicolon`,
  `CannotFindSymbol`, `IncompatibleTypes`, `MissingReturn`, `UninitializedVariable`. One compile
  with several errors logs each of them. Anything unrecognized is kept as `OtherCompileError`.
- **Java runtime:** exceptions like `NullPointerException` and `ArrayIndexOutOfBoundsException`.

## How time-to-fix works

For each file, a *fix* starts at the first failing run and ends at the next clean run of the same
file. Repeated failures in between belong to the same fix. Files that haven't had a clean run yet
are reported as unresolved and left out of the averages. Runs without a file (such as
`python -c "..."`) can't be tracked this way.

## Privacy

Everything stays on your machine, in `~/.errorjournal/journal.db`. Nothing is uploaded. Set the
`EJ_DB` environment variable to use a different database file. The journal stores the raw error
text of failed runs, which can include file paths, so don't share the database file. The dashboard
only contains counts, error types and timestamps.

## Limitations

- Only stderr is captured. Stdout and stdin pass straight through, so interactive programs work.
- Python and Java only for now.
- Classification is regex-based, so unusual error formats may land in `OtherCompileError` or be
  missed. Issues and sample outputs are welcome.
- Tested on Windows and Linux.

## Development

```bash
git clone https://github.com/MedhasreeSuram/error-journal
cd error-journal
python -m venv venv && source venv/bin/activate    # Windows Git Bash: source venv/Scripts/activate
python -m pip install -e . pytest
python -m pytest
```

To see the dashboard with realistic sample data (never touches your real journal):

```bash
python scripts/seed_demo.py
EJ_DB=demo/journal.db ej dashboard -o demo/dashboard.html
```

## Future Improvements
- Measure parser accuracy.
- Make parsers pluggable and add a third language (C or C++ support).

## License

MIT
