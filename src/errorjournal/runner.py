"""Run a command, show its stderr live, and log the result."""
import os
import shlex
import subprocess
import sys
import time
from datetime import datetime

from errorjournal import db
from errorjournal.parsers import parse_errors


def guess_target_file(args: list[str]) -> str | None:
    """Best guess at which file a command is about (used to detect 'fixed' later).

    `python hw.py` -> hw.py, `javac Main.java` -> Main.java, `java Main` -> Main.java.
    """
    for arg in args[1:]:  # args[0] is the program itself
        if arg.startswith("-"):
            continue
        if os.path.isfile(arg):
            return os.path.abspath(arg)
        if os.path.isfile(arg + ".java"):
            return os.path.abspath(arg + ".java")
    return None


def _log_safely(**fields) -> None:
    """Logging must never break the user's run, so swallow and report any failure."""
    try:
        errors = parse_errors(fields["stderr"]) if fields["exit_code"] != 0 else []
        db.record_run(errors=errors, **fields)
    except Exception as exc:  # noqa: BLE001 - deliberately broad
        print(f"ej: could not log this run ({exc})", file=sys.stderr)


def run_and_log(program_args: list[str]) -> int:
    """Run the command, stream its stderr, log it, and return its exit code."""
    captured: list[str] = []
    started_at = datetime.now().astimezone().isoformat()
    command_str = shlex.join(program_args)
    target_file = guess_target_file(program_args)
    start_time = time.monotonic()
    return_code = 0

    try:
        with subprocess.Popen(
            program_args,
            stderr=subprocess.PIPE,
            encoding="utf-8",
            errors="replace",
            shell=False,
        ) as proc:
            if proc.stderr:
                for line in proc.stderr:
                    sys.stderr.write(line)
                    sys.stderr.flush()
                    captured.append(line)
            return_code = proc.wait()
    except KeyboardInterrupt:
        return_code = 130
        sys.stderr.write("\nProcess interrupted by user.\n")
        sys.stderr.flush()
    except FileNotFoundError:
        print(f"Error: Command '{program_args[0]}' not found.", file=sys.stderr)
        return_code = 127
    finally:
        _log_safely(
            started_at=started_at,
            command=command_str,
            target_file=target_file,
            exit_code=return_code,
            duration_ms=int((time.monotonic() - start_time) * 1000),
            stderr="".join(captured),
        )
    return return_code
