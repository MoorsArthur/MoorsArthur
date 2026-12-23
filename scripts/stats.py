"""Draw the profile's streak card (dark and light SVG) from GitHub's contribution calendar.

Usage: stats.py <login> <out-dir>. Needs the gh CLI with GH_TOKEN (or a local gh login).
"""
import datetime as dt
import json
import pathlib
import subprocess
import sys

QUERY = """query($login:String!,$from:DateTime,$to:DateTime){user(login:$login){
contributionsCollection(from:$from,to:$to){contributionYears contributionCalendar{
totalContributions weeks{contributionDays{date contributionCount}}}}}}"""

THEMES = {
    "dark": {"bg": "#161b22", "fg": "#f0f6fc", "muted": "#9198a1", "rule": "#262c36"},
    "light": {"bg": "#f6f8fa", "fg": "#1f2328", "muted": "#59636e", "rule": "#e4e8ec"},
}
ACCENT = "#3B82F6"
FONT = "-apple-system,'Segoe UI',Helvetica,Arial,sans-serif"


def fetch(login, **span):
    args = ["gh", "api", "graphql", "-f", f"query={QUERY}", "-f", f"login={login}"]
    for key, value in span.items():
        args += ["-f", f"{key}={value}"]
    out = subprocess.run(args, check=True, capture_output=True, text=True).stdout
    return json.loads(out)["data"]["user"]["contributionsCollection"]


def days_of(collection):
    return {
        day["date"]: day["contributionCount"]
        for week in collection["contributionCalendar"]["weeks"]
        for day in week["contributionDays"]
    }


def streaks(days):
    """Return (current, longest). A still-empty today does not break the current streak."""
    counts = [days[date] for date in sorted(days)]
    longest = run = 0
    for count in counts:
        run = run + 1 if count else 0
        longest = max(longest, run)
    if counts and not counts[-1]:
        counts = counts[:-1]
    current = 0
    for count in reversed(counts):
        if not count:
            break
        current += 1
    return current, longest


def card(theme, figures, weekly):
    c = THEMES[theme]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1200" height="320" viewBox="0 0 1200 320" '
        f'role="img" aria-label="{", ".join(f"{v} {k}" for v, k in figures)}">',
        f'<rect width="1200" height="320" rx="14" fill="{c["bg"]}"/>',
    ]
    for i, (value, label) in enumerate(figures):
        x = 64 + i * 380
        parts.append(
            f'<text x="{x}" y="98" font-family="{FONT}" font-size="60" font-weight="700" '
            f'fill="{c["fg"]}">{value}</text>'
            f'<text x="{x + 2}" y="136" font-family="{FONT}" font-size="24" '
            f'fill="{c["muted"]}">{label}</text>'
        )
    top = max(weekly) or 1
    step = 1072 / len(weekly)
    parts.append(f'<path d="M64 276.5H1136" stroke="{c["rule"]}" stroke-width="1.5"/>')
    for i, total in enumerate(weekly):
        if total:
            height = max(4, round(100 * total / top))
            parts.append(
                f'<rect x="{64 + i * step:.1f}" y="{276 - height}" width="{step - 5:.1f}" '
                f'height="{height}" rx="2" fill="{ACCENT}"/>'
            )
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


def main(login, out_dir):
    last_year = fetch(login)
    every_day = {}
    today = dt.datetime.now(dt.timezone.utc)
    for year in last_year["contributionYears"]:
        end = today.strftime("%Y-%m-%dT%H:%M:%SZ") if year == today.year else f"{year}-12-31T23:59:59Z"
        every_day.update(days_of(fetch(login, **{"from": f"{year}-01-01T00:00:00Z", "to": end})))
    current, longest = streaks(every_day)
    calendar = last_year["contributionCalendar"]
    weekly = [sum(d["contributionCount"] for d in w["contributionDays"]) for w in calendar["weeks"]]
    figures = [
        (f"{current}", "day streak"),
        (f"{longest}", "longest streak"),
        (f'{calendar["totalContributions"]:,}', "contributions in the last year"),
    ]
    out = pathlib.Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for theme in THEMES:
        (out / f"stats-{theme}.svg").write_text(card(theme, figures, weekly), encoding="utf-8")
    print(figures)


if __name__ == "__main__":
    main(*sys.argv[1:3])
