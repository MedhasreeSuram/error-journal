"""`ej dashboard`: one self-contained HTML page with charts of your error history."""
import json
from collections import Counter
from contextlib import closing
from datetime import date, datetime, timedelta
from pathlib import Path

from errorjournal import db, stats

WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]
EVENING_HOUR = 20          # "before 8pm" vs "after 8pm" comparison
MIN_RUNS_FOR_COMPARISON = 5
MAX_DAYS_SHOWN = 30


def _pct(part: int, whole: int) -> int:
    return round(100 * part / whole) if whole else 0


def _plural(n: int, word: str) -> str:
    return f"{n} {word}" if n == 1 else f"{n} {word}s"


def build_insights(runs, errors, fix_times) -> list[str]:
    """Plain-English sentences about your patterns.

    runs:      [(datetime, exit_code)]
    errors:    [(error_type, datetime)]
    fix_times: [(error_type, n_fixes, avg_seconds)] from stats.avg_fix_time_by_type
    """
    insights: list[str] = []

    if errors:
        counts = Counter(t for t, _ in errors)
        top_type, n = counts.most_common(1)[0]
        sentence = f"You've hit {top_type} {_plural(n, 'time')}"
        days = Counter(dt.weekday() for t, dt in errors if t == top_type)
        best_day = min(days, key=lambda d: (-days[d], d))
        if n >= 3 and days[best_day] >= 2 and days[best_day] / n >= 0.4:
            sentence += f", mostly on {WEEKDAYS[best_day]}s"
        insights.append(sentence + ".")

    if fix_times:
        error_type, _, avg = fix_times[0]
        insights.append(f"Your average time-to-fix for {error_type} is {stats.format_duration(avg)}.")

    early = [code for dt, code in runs if dt.hour < EVENING_HOUR]
    late = [code for dt, code in runs if dt.hour >= EVENING_HOUR]
    if len(early) >= MIN_RUNS_FOR_COMPARISON and len(late) >= MIN_RUNS_FOR_COMPARISON:
        rate_early = _pct(sum(c != 0 for c in early), len(early))
        rate_late = _pct(sum(c != 0 for c in late), len(late))
        if rate_early < rate_late:
            drop = round(100 * (rate_late - rate_early) / rate_late)
            insights.append(
                f"Your failure rate is {drop}% lower before 8pm ({rate_early}% vs {rate_late}% after)."
            )
        elif rate_late < rate_early:
            drop = round(100 * (rate_early - rate_late) / rate_early)
            insights.append(
                f"Your failure rate is {drop}% lower after 8pm ({rate_late}% vs {rate_early}% before)."
            )

    if not insights:
        insights.append("Run more code through ej to start seeing patterns.")
    return insights


def collect(conn, now: datetime | None = None) -> dict:
    """Everything the page needs, as plain JSON-able data. No messages, commands, or paths."""
    now = now or datetime.now().astimezone()
    runs = [
        (datetime.fromisoformat(r["started_at"]), r["exit_code"])
        for r in conn.execute("SELECT started_at, exit_code FROM runs ORDER BY id")
    ]
    errors = [
        (r["error_type"], datetime.fromisoformat(r["started_at"]))
        for r in conn.execute(
            "SELECT e.error_type, r.started_at FROM errors e JOIN runs r ON r.id = e.run_id"
        )
    ]
    fix_times = stats.avg_fix_time_by_type(stats.fix_episodes(conn))

    failed = sum(1 for _, code in runs if code != 0)

    top = Counter(t for t, _ in errors).most_common(10)

    per_day = Counter(dt.date() for _, dt in errors)
    day_labels, day_counts = [], []
    if per_day:
        last = max(per_day)
        first = max(min(per_day), last - timedelta(days=MAX_DAYS_SHOWN - 1))
        d = first
        while d <= last:
            day_labels.append(d.strftime("%m-%d"))
            day_counts.append(per_day.get(d, 0))
            d += timedelta(days=1)

    hour_runs, hour_failed = [0] * 24, [0] * 24
    for dt, code in runs:
        hour_runs[dt.hour] += 1
        if code != 0:
            hour_failed[dt.hour] += 1

    weekday_counts = [0] * 7
    for _, dt in errors:
        weekday_counts[dt.weekday()] += 1

    shown_fixes = fix_times[:8]
    return {
        "generated": now.strftime("%Y-%m-%d %H:%M"),
        "totals": {"runs": len(runs), "failed": failed, "rate_pct": _pct(failed, len(runs))},
        "top_errors": {"labels": [t for t, _ in top], "counts": [n for _, n in top]},
        "by_day": {"labels": day_labels, "counts": day_counts},
        "by_hour": {"runs": hour_runs, "failed": hour_failed},
        "by_weekday": {"labels": [d[:3] for d in WEEKDAYS], "counts": weekday_counts},
        "fix_times": {
            "labels": [t for t, _, _ in shown_fixes],
            "minutes": [round(avg / 60, 1) for _, _, avg in shown_fixes],
            "counts": [n for _, n, _ in shown_fixes],
        },
        "insights": build_insights(runs, errors, fix_times),
    }


def render_html(data: dict) -> str:
    # "</" would end the <script> block early, so escape it.
    payload = json.dumps(data).replace("</", "<\\/")
    return TEMPLATE.replace("__DATA__", payload)


def default_output_path() -> Path:
    return db.get_db_path().parent / "dashboard.html"


def write_dashboard(output: Path | None = None) -> Path:
    path = Path(output) if output else default_output_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    conn = db.get_connection()
    with closing(conn):
        data = collect(conn)
    path.write_text(render_html(data), encoding="utf-8")
    return path


TEMPLATE = r"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Error Journal</title>
<style>
  :root { --bg:#f7f7f9; --fg:#1d1d22; --muted:#6b6b76; --card:#ffffff; --line:#e3e3ea; --accent:#4f6bed; --accent2:#c9d2fb; }
  @media (prefers-color-scheme: dark) {
    :root { --bg:#15161a; --fg:#ececf1; --muted:#9a9aa6; --card:#1e1f25; --line:#2c2d35; --accent:#8da2ff; --accent2:#3a4166; }
  }
  * { box-sizing: border-box; }
  body { margin:0; padding:2rem 1rem; background:var(--bg); color:var(--fg);
         font:15px/1.5 system-ui, -apple-system, "Segoe UI", Roboto, sans-serif; }
  main { max-width:1000px; margin:0 auto; }
  h1 { margin:0 0 .25rem; font-size:1.8rem; }
  h2 { margin:0 0 .75rem; font-size:1rem; }
  .sub { color:var(--muted); margin:0 0 1.5rem; }
  .cards { display:grid; grid-template-columns:repeat(auto-fit,minmax(160px,1fr)); gap:1rem; margin-bottom:1rem; }
  .card, .panel { background:var(--card); border:1px solid var(--line); border-radius:12px; padding:1rem 1.25rem; }
  .num { font-size:2rem; font-weight:700; }
  .lbl { color:var(--muted); }
  .insights ul { margin:0; padding-left:1.2rem; }
  .insights li { margin:.25rem 0; }
  .grid { display:grid; grid-template-columns:repeat(auto-fit,minmax(420px,1fr)); gap:1rem; margin-top:1rem; }
  .empty { display:none; color:var(--muted); margin:0; }
  canvas { max-height:320px; }
  @media (max-width:520px) { .grid { grid-template-columns:1fr; } }
</style>
</head>
<body>
<main>
  <h1>Error Journal</h1>
  <p class="sub">Generated <span id="generated"></span></p>

  <section class="cards">
    <div class="card"><div class="num" id="n-runs">0</div><div class="lbl">runs logged</div></div>
    <div class="card"><div class="num" id="n-failed">0</div><div class="lbl">failed runs</div></div>
    <div class="card"><div class="num" id="n-rate">0%</div><div class="lbl">failure rate</div></div>
  </section>

  <section class="panel insights">
    <h2>Your patterns</h2>
    <ul id="insight-list"></ul>
  </section>

  <section class="grid">
    <div class="panel"><h2>Most common errors</h2><canvas id="c-top"></canvas><p class="empty" id="e-top">Not enough data yet.</p></div>
    <div class="panel"><h2>Average time to fix (minutes)</h2><canvas id="c-fix"></canvas><p class="empty" id="e-fix">No fixed errors yet. Fix a failing file and re-run it with ej.</p></div>
    <div class="panel"><h2>Errors per day</h2><canvas id="c-day"></canvas><p class="empty" id="e-day">Not enough data yet.</p></div>
    <div class="panel"><h2>Errors by weekday</h2><canvas id="c-weekday"></canvas><p class="empty" id="e-weekday">Not enough data yet.</p></div>
    <div class="panel"><h2>Runs by hour of day</h2><canvas id="c-hour"></canvas><p class="empty" id="e-hour">Not enough data yet.</p></div>
  </section>
</main>

<script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.1/dist/chart.umd.min.js"></script>
<script>
const DATA = __DATA__;

function setText(id, text) { document.getElementById(id).textContent = text; }

setText("generated", DATA.generated);
setText("n-runs", DATA.totals.runs);
setText("n-failed", DATA.totals.failed);
setText("n-rate", DATA.totals.rate_pct + "%");

const list = document.getElementById("insight-list");
DATA.insights.forEach(function (text) {
  const li = document.createElement("li");
  li.textContent = text;
  list.appendChild(li);
});

const style = getComputedStyle(document.documentElement);
const ACCENT = style.getPropertyValue("--accent").trim() || "#4f6bed";
const ACCENT2 = style.getPropertyValue("--accent2").trim() || "#c9d2fb";
if (typeof Chart !== "undefined") {
  Chart.defaults.color = style.getPropertyValue("--muted").trim() || "#6b6b76";
}

function draw(canvasId, emptyId, hasData, config) {
  const canvas = document.getElementById(canvasId);
  const empty = document.getElementById(emptyId);
  if (!hasData) { canvas.style.display = "none"; empty.style.display = "block"; return; }
  if (typeof Chart === "undefined") {
    canvas.style.display = "none";
    empty.textContent = "Charts need internet access (Chart.js loads from a CDN).";
    empty.style.display = "block";
    return;
  }
  new Chart(canvas, config);
}

const noLegend = { legend: { display: false } };
const intTicks = { beginAtZero: true, ticks: { precision: 0 } };

draw("c-top", "e-top", DATA.top_errors.labels.length > 0, {
  type: "bar",
  data: { labels: DATA.top_errors.labels, datasets: [{ data: DATA.top_errors.counts, backgroundColor: ACCENT, maxBarThickness: 28 }] },
  options: { indexAxis: "y", plugins: noLegend, scales: { x: intTicks } }
});

draw("c-fix", "e-fix", DATA.fix_times.labels.length > 0, {
  type: "bar",
  data: { labels: DATA.fix_times.labels, datasets: [{ data: DATA.fix_times.minutes, backgroundColor: ACCENT, maxBarThickness: 28 }] },
  options: { indexAxis: "y", plugins: noLegend, scales: { x: { beginAtZero: true } } }
});

draw("c-day", "e-day", DATA.by_day.labels.length > 0, {
  type: "bar",
  data: { labels: DATA.by_day.labels, datasets: [{ data: DATA.by_day.counts, backgroundColor: ACCENT }] },
  options: { plugins: noLegend, scales: { y: intTicks } }
});

draw("c-weekday", "e-weekday", DATA.by_weekday.counts.some(function (n) { return n > 0; }), {
  type: "bar",
  data: { labels: DATA.by_weekday.labels, datasets: [{ data: DATA.by_weekday.counts, backgroundColor: ACCENT }] },
  options: { plugins: noLegend, scales: { y: intTicks } }
});

const hourLabels = Array.from({ length: 24 }, function (_, h) { return String(h); });
draw("c-hour", "e-hour", DATA.totals.runs > 0, {
  type: "bar",
  data: {
    labels: hourLabels,
    datasets: [
      { label: "All runs", data: DATA.by_hour.runs, backgroundColor: ACCENT2 },
      { label: "Failed runs", data: DATA.by_hour.failed, backgroundColor: ACCENT }
    ]
  },
  options: { scales: { y: intTicks } }
});
</script>
</body>
</html>
"""
