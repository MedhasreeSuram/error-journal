"""Fill a throwaway journal with realistic sample runs, for screenshots and demos.

It never touches your real journal: it writes to demo/journal.db unless you pass --db.

    python scripts/seed_demo.py
    EJ_DB=demo/journal.db ej stats
    EJ_DB=demo/journal.db ej dashboard -o demo/dashboard.html
"""
import argparse
import os
import random
from datetime import datetime, timedelta, timezone
from pathlib import Path

PYTHON_ERRORS = {  # error type -> weight
    "IndexError": 30, "KeyError": 12, "TypeError": 14, "NameError": 12,
    "ValueError": 8, "SyntaxError": 10, "AttributeError": 6,
}
JAVA_ERRORS = {
    "CannotFindSymbol": 30, "MissingSemicolon": 25, "IncompatibleTypes": 20,
    "NullPointerException": 10, "ArrayIndexOutOfBoundsException": 10, "MissingReturn": 5,
}
FILES = [  # (path, language, command prefix)
    ("/home/student/cs1331/hw3.py", "python", "python"),
    ("/home/student/cs1331/lab5.py", "python", "python"),
    ("/home/student/cs2050/graph.py", "python", "python"),
    ("/home/student/cs1331/Main.java", "java", "javac"),
    ("/home/student/cs1331/Library.java", "java", "javac"),
]
FIX_MINUTES = {  # typical minutes to fix, by error type: (low, high)
    "SyntaxError": (1, 4), "MissingSemicolon": (1, 3), "NameError": (2, 7),
    "CannotFindSymbol": (3, 10), "TypeError": (4, 12), "KeyError": (4, 12),
    "IncompatibleTypes": (4, 12), "IndexError": (6, 20), "ValueError": (3, 10),
    "AttributeError": (5, 15), "NullPointerException": (8, 25),
    "ArrayIndexOutOfBoundsException": (6, 18), "MissingReturn": (3, 8),
}


def pick(rng, weights):
    return rng.choices(list(weights), weights=list(weights.values()))[0]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--db", default="demo/journal.db", help="where to write the demo journal")
    ap.add_argument("--days", type=int, default=21, help="how many days of history")
    ap.add_argument("--seed", type=int, default=7, help="same seed = same data")
    args = ap.parse_args()

    db_path = Path(args.db)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    if db_path.exists():
        db_path.unlink()
    os.environ["EJ_DB"] = str(db_path)  # must be set before errorjournal opens the database

    from errorjournal import db
    from errorjournal.parsers import ParsedError

    rng = random.Random(args.seed)
    tz = timezone(timedelta(hours=-5))
    now = datetime.now(tz)
    runs = 0

    def record(when, path, language, prefix, error_type):
        nonlocal runs
        errors = [] if error_type is None else [ParsedError(language, error_type, "", path, rng.randint(3, 60))]
        command = f"{prefix} {os.path.basename(path)}"
        db.record_run(when.isoformat(timespec="seconds"), command, path,
                      0 if error_type is None else 1, rng.randint(30, 400), "", errors)
        runs += 1

    for offset in range(args.days, -1, -1):
        day = (now - timedelta(days=offset)).replace(hour=0, minute=0, second=0, microsecond=0)
        sunday = day.weekday() == 6
        for _ in range(rng.choice([1, 2, 2, 3, 3, 4]) + (3 if sunday else 0)):
            path, language, prefix = rng.choice(FILES)
            weights = dict(PYTHON_ERRORS if language == "python" else JAVA_ERRORS)
            if "IndexError" in weights:
                weights["IndexError"] *= 15 if sunday else 1
            when = day + timedelta(hours=rng.choice([10, 11, 13, 14, 15, 16, 17, 19, 20, 21, 22, 23]),
                                   minutes=rng.randint(0, 59))
            if when > now:
                continue          # don't invent runs in the future
            late = when.hour >= 20
            fail_chance = 0.6 if late else 0.35
            failures = 0
            while failures < 4 and when <= now and rng.random() < fail_chance:
                error_type = pick(rng, weights)
                record(when, path, language, prefix, error_type)
                low, high = FIX_MINUTES[error_type]
                when += timedelta(minutes=rng.randint(low, high), seconds=rng.randint(0, 59))
                failures += 1
                fail_chance *= 0.6
            if when <= now:
                record(when, path, language, prefix, None)   # the clean run that ends the session

    print(f"Wrote {runs} sample runs to {db_path}")
    print("\nNext:")
    print(f"  EJ_DB={db_path} ej stats")
    print(f"  EJ_DB={db_path} ej dashboard -o {db_path.parent / 'dashboard.html'}")


if __name__ == "__main__":
    main()
