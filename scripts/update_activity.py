"""Build profile activity SVGs from GitHub's API without third-party services."""

import json
import os
import subprocess
from datetime import datetime, timezone
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
QUERY = """
query ProfileActivity($login: String!, $after: String) {
  user(login: $login) {
    login
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
    repositories(first: 100, after: $after, privacy: PUBLIC, ownerAffiliations: [OWNER]) {
      totalCount
      nodes { stargazerCount }
      pageInfo { hasNextPage endCursor }
    }
  }
}
"""


def fetch_activity(login):
    cursor = None
    stars = 0
    profile = None
    while True:
        result = subprocess.run(
            ["gh", "api", "graphql", "--input", "-"],
            input=json.dumps({"query": QUERY, "variables": {"login": login, "after": cursor}}),
            capture_output=True, text=True, check=True,
        )
        response = json.loads(result.stdout)
        if response.get("errors"):
            raise RuntimeError(json.dumps(response["errors"]))
        user = response["data"]["user"]
        if not user:
            raise RuntimeError("GitHub user was not found")
        repos = user["repositories"]
        stars += sum(repo["stargazerCount"] for repo in repos["nodes"])
        if profile is None:
            contribution = user["contributionsCollection"]
            calendar = contribution["contributionCalendar"]
            profile = {
                "schemaVersion": 1,
                "login": user["login"],
                "publicRepositories": repos["totalCount"],
                "contributionsPastYear": calendar["totalContributions"],
                "commitsPastYear": contribution["totalCommitContributions"],
                "pullRequestsPastYear": contribution["totalPullRequestContributions"],
                "issuesPastYear": contribution["totalIssueContributions"],
                "weeks": calendar["weeks"],
            }
        if not repos["pageInfo"]["hasNextPage"]:
            break
        next_cursor = repos["pageInfo"]["endCursor"]
        if not next_cursor or next_cursor == cursor:
            raise RuntimeError("Repository pagination did not advance")
        cursor = next_cursor
    profile["starsOnPublicRepositories"] = stars
    return profile


def render_svg(data, dark):
    palette = (
        {"bg": "#0b1220", "line": "#23374b", "text": "#f1f5f9", "muted": "#94a3b8", "accent": "#67e8f9",
         "levels": ["#1e293b", "#164e63", "#0e7490", "#06b6d4", "#67e8f9"]}
        if dark else
        {"bg": "#f8fafc", "line": "#dbe5ef", "text": "#0f172a", "muted": "#64748b", "accent": "#075985",
         "levels": ["#e2e8f0", "#a5f3fc", "#67e8f9", "#0891b2", "#075985"]}
    )
    login = escape(data["login"])
    metrics = [
        ("Contributions · past year", data["contributionsPastYear"]),
        ("Commits · past year", data["commitsPastYear"]),
        ("Public repositories", data["publicRepositories"]),
        ("Stars · public repositories", data["starsOnPublicRepositories"]),
        ("Pull requests · past year", data["pullRequestsPastYear"]),
        ("Issues · past year", data["issuesPastYear"]),
    ]
    desc = escape(
        f"{data['login']}: " + "; ".join(f"{label}: {value}" for label, value in metrics)
    )
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="760" height="360" viewBox="0 0 760 360" role="img" aria-labelledby="title desc">',
        f'<title id="title">{login} — GitHub activity</title><desc id="desc">{desc}</desc>',
        f'<rect x=".5" y=".5" width="759" height="359" rx="20" fill="{palette["bg"]}" stroke="{palette["line"]}"/>',
        '<g font-family="-apple-system,BlinkMacSystemFont,Segoe UI,Arial,sans-serif">',
        f'<text x="28" y="37" fill="{palette["accent"]}" font-size="19" font-weight="700">GitHub activity</text>',
        f'<text x="732" y="37" text-anchor="end" fill="{palette["muted"]}" font-size="12">@{login}</text>',
    ]
    for index, (label, value) in enumerate(metrics):
        x = 28 + (index % 3) * 244
        y = 77 + (index // 3) * 65
        parts.extend([
            f'<text x="{x}" y="{y}" fill="{palette["text"]}" font-size="27" font-weight="700">{value:,}</text>',
            f'<text x="{x}" y="{y+21}" fill="{palette["muted"]}" font-size="11.5">{escape(label)}</text>',
        ])
    parts.extend([
        f'<path d="M28 180H732" stroke="{palette["line"]}"/>',
        f'<text x="28" y="205" fill="{palette["muted"]}" font-size="11">Contribution calendar · past year</text>',
    ])
    levels = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
    weeks = data["weeks"]
    step = min(13, 700 / max(len(weeks), 1))
    for column, week in enumerate(weeks):
        for day in week["contributionDays"]:
            date = datetime.strptime(day["date"], "%Y-%m-%d")
            row = (date.weekday() + 1) % 7
            level = levels.index(day["contributionLevel"])
            label = escape(f"{day['date']}: {day['contributionCount']} contributions")
            parts.append(
                f'<rect x="{28+column*step:.2f}" y="{219+row*13}" width="{step-3:.2f}" height="10" rx="2" fill="{palette["levels"][level]}"><title>{label}</title></rect>'
            )
    stamp = escape(data["updatedAt"].replace("T", " ").replace("+00:00", " UTC"))
    parts.extend([
        f'<text x="28" y="338" fill="{palette["muted"]}" font-size="10">Updated {stamp} · Source: GitHub API</text>',
        f'<text x="591" y="338" fill="{palette["muted"]}" font-size="10">Less</text>',
    ])
    for index, color in enumerate(palette["levels"]):
        parts.append(f'<rect x="{620+index*14}" y="329" width="10" height="10" rx="2" fill="{color}"/>')
    parts.append(f'<text x="696" y="338" fill="{palette["muted"]}" font-size="10">More</text></g></svg>\n')
    return "\n".join(parts)


def main():
    login = os.environ.get("PROFILE_USERNAME", "JSHibatullah")
    data = fetch_activity(login)
    directory = ROOT / "assets"
    snapshot = directory / "activity.json"
    previous = json.loads(snapshot.read_text()) if snapshot.exists() else {}
    previous_metrics = {key: value for key, value in previous.items() if key != "updatedAt"}
    if previous_metrics == data:
        data["updatedAt"] = previous["updatedAt"]
    else:
        data["updatedAt"] = datetime.now(timezone.utc).replace(microsecond=0).isoformat()
    # Fetch/validate all data before touching the previous successful snapshot.
    outputs = {"activity.json": json.dumps(data, indent=2) + "\n"}
    for theme in ["light", "dark"]:
        outputs[f"github-activity-{theme}.svg"] = render_svg(data, theme == "dark")
    directory.mkdir(exist_ok=True)
    for name, content in outputs.items():
        target = directory / name
        if not target.exists() or target.read_text() != content:
            target.write_text(content)
    print(f"Updated activity for {login}: {data['contributionsPastYear']} contributions, {data['publicRepositories']} public repositories.")


if __name__ == "__main__":
    main()
