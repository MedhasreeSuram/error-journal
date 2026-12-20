"""Numbers about your mistakes: what you hit most, and how long fixes take."""
from collections import defaultdict
from contextlib import closing
from dataclasses import dataclass
from datetime import datetime

from errorjournal import db


@dataclass(frozen=True)
class FixEpisode:
    """A stretch of failing runs of one file, ending at its next clean run (if any)."""
    target_file: str
    first_run_id: int
    error_types: tuple[str, ...]
    failed_at: datetime
    fixed_at: datetime | None

    @property
    def seconds(self) -> float | None:
        if self.fixed_at is None:
            return None
        return (self.fixed_at - self.failed_at).total_seconds()


def fix_episodes(conn) -> list[FixEpisode]:
    """Group runs per file: first failure -> next clean run = one episode."""
    types_by_run = defaultdict(list)
    for row in conn.execute("SELECT run_id, error_type FROM errors ORDER BY id"):
        if row["error_type"] not in types_by_run[row["run_id"]]:
            types_by_run[row["run_id"]].append(row["error_type"])

    rows = conn.execute(
        "SELECT id, started_at, target_file, exit_code FROM runs "
        "WHERE target_file IS NOT NULL ORDER BY target_file, id"
    ).fetchall()

    episodes: list[FixEpisode] = []
    open_run = None  # the first failing run of the current streak
    current_file = None
    for row in rows:
        if row["target_file"] != current_file:  # new file: close out the old one
            if open_run is not None:
                episodes.append(_episode(open_run, None, types_by_run))
            current_file, open_run = row["target_file"], None
        if row["exit_code"] != 0:
            if open_run is None:
                open_run = row
        elif open_run is not None:
            episodes.append(_episode(open_run, row, types_by_run))
            open_run = None
    if open_run is not None:
        episodes.append(_episode(open_run, None, types_by_run))
    return episodes


def _episode(first_fail, fix, types_by_run) -> FixEpisode:
    return FixEpisode(
        target_file=first_fail["target_file"],
        first_run_id=first_fail["id"],
        error_types=tuple(types_by_run.get(first_fail["id"]) or ["Unclassified"]),
        failed_at=datetime.fromisoformat(first_fail["started_at"]),
        fixed_at=datetime.fromisoformat(fix["started_at"]) if fix else None,
    )


def avg_fix_time_by_type(episodes: list[FixEpisode]) -> list[tuple[str, int, float]]:
    """[(error_type, number_of_fixes, average_seconds)], most frequent first."""
    buckets = defaultdict(list)
    for ep in episodes:
        if ep.seconds is not None:
            for error_type in ep.error_types:
                buckets[error_type].append(ep.seconds)
    result = [(t, len(v), sum(v) / len(v)) for t, v in buckets.items()]
    return sorted(result, key=lambda r: (-r[1], r[0]))


def top_errors(conn, limit: int = 10) -> list[tuple[str, str, int]]:
    """[(error_type, language, count)] most frequent first."""
    rows = conn.execute(
        "SELECT error_type, language, COUNT(*) AS n FROM errors "
        "GROUP BY error_type, language ORDER BY n DESC, error_type LIMIT ?",
        (limit,),
    ).fetchall()
    return [(r["error_type"], r["language"], r["n"]) for r in rows]


def run_counts(conn) -> tuple[int, int]:
    """(total_runs, failed_runs)"""
    row = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(exit_code != 0), 0) AS failed FROM runs"
    ).fetchone()
    return row["total"], row["failed"]


def format_duration(seconds: float) -> str:
    seconds = int(round(seconds))
    if seconds < 60:
        return f"{seconds}s"
    minutes, secs = divmod(seconds, 60)
    if minutes < 60:
        return f"{minutes}m {secs}s"
    hours, minutes = divmod(minutes, 60)
    return f"{hours}h {minutes}m"


def summary() -> dict:
    """Everything `ej stats` needs, in one connection."""
    conn = db.get_connection()
    with closing(conn):
        episodes = fix_episodes(conn)
        total, failed = run_counts(conn)
        return {
            "total": total,
            "failed": failed,
            "top_errors": top_errors(conn),
            "fix_times": avg_fix_time_by_type(episodes),
            "unresolved": sum(1 for e in episodes if e.fixed_at is None),
        }
