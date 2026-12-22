import json
import subprocess
from collections import Counter
from datetime import datetime, timedelta, timezone
from html import escape
from pathlib import Path
from string import Template

owner = "christiantanega"
today = datetime.now(timezone(timedelta(hours=8))).date()
year = today.year
query = """
query($login: String!, $cursor: String, $start: DateTime!, $end: DateTime!) {
  user(login: $login) {
    contributionsCollection(from: $start, to: $end) {
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date weekday contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, after: $cursor, privacy: PUBLIC, ownerAffiliations: [OWNER]) {
      totalCount
      nodes { name isFork primaryLanguage { name } }
      pageInfo { hasNextPage endCursor }
    }
  }
}"""
args = ["gh", "api", "graphql", "-f", f"login={owner}", "-f", f"query={query}",
        "-f", f"start={year}-01-01T00:00:00Z", "-f", f"end={year}-12-31T23:59:59Z"]
repos = []
cursor = []
while True:
    user = json.loads(subprocess.check_output(args + cursor))["data"]["user"]
    page = user["repositories"]
    repos.extend(page["nodes"])
    if not page["pageInfo"]["hasNextPage"]:
        break
    cursor = ["-f", "cursor=" + page["pageInfo"]["endCursor"]]

projects = [r for r in repos if not r["isFork"] and r["name"].lower() != owner]
counts = Counter(r["primaryLanguage"]["name"] for r in projects if r["primaryLanguage"])
languages = []
for i, (name, count) in enumerate(counts.most_common(3)):
    y = 235 + 29 * i
    label = escape(name.upper() if len(name) <= 12 else name[:11] + "…")
    languages.append(f'<text x="772" y="{y}" fill="#72f8ff" font-size="18">{label}</text>'
                     f'<text x="973" y="{y}" text-anchor="end" fill="#fcee09">{count:02}</text>')

calendar = user["contributionsCollection"]["contributionCalendar"]
levels = {"NONE": "#362137", "FIRST_QUARTILE": "#197987", "SECOND_QUARTILE": "#58efff",
          "THIRD_QUARTILE": "#ff5362", "FOURTH_QUARTILE": "#fcee09"}
paths = {level: [] for level in levels}
total = 0
days = set()
for x, week in enumerate(calendar["weeks"]):
    for day in week["contributionDays"]:
        total += day["contributionCount"]
        days.add(day["date"])
        paths[day["contributionLevel"]].append(f'M{x*13} {day["weekday"]*12}h10v9H{x*13}z')

expected_days = today.replace(month=12, day=31).timetuple().tm_yday
if (len(days) != expected_days or min(days) != f"{year}-01-01" or max(days) != f"{year}-12-31"
        or total != calendar["totalContributions"] or len(repos) != page["totalCount"]):
    raise ValueError("Incomplete GitHub activity or repository data")
signal = [f'<path fill="{levels[level]}" d="{"".join(cells)}"/>' for level, cells in paths.items() if cells]
template = Template(Path(".github/character.svg.in").read_text(encoding="utf-8"))
svg = template.substitute(date=today, year=year, contributions=total,
                          repos=len(repos), projects=f"{len(projects):02}",
                          languages="\n    ".join(languages), signal="\n    ".join(signal))
Path("cyberpunk/character.svg").write_text(svg, encoding="utf-8")
