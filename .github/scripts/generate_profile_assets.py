#!/usr/bin/env python3
"""Generate the profile SVGs (stats, trophies, contributions, languages).

Data comes from the GitHub GraphQL API. To include PRIVATE repositories and
private contributions, provide a personal access token in the PROFILE_TOKEN
secret (classic PAT with `repo` + `read:user`). Without it, the workflow falls
back to the default GITHUB_TOKEN, which only sees public data.
"""
import json, os, sys, urllib.request, html
from pathlib import Path

USER = "6voldemort9"
TOKEN = os.environ.get("PROFILE_TOKEN") or os.environ["GITHUB_TOKEN"]
HAS_PAT = bool(os.environ.get("PROFILE_TOKEN"))
ROOT = Path("assets")
ROOT.mkdir(exist_ok=True)

if not HAS_PAT:
    print("WARNING: PROFILE_TOKEN not set -> private repositories and contributions are NOT counted.", file=sys.stderr)


def graphql(query, variables=None):
    body = json.dumps({"query": query, "variables": variables or {}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Bearer {TOKEN}",
            "Content-Type": "application/json",
            "User-Agent": "6voldemort9-profile-assets",
        },
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        out = json.loads(r.read().decode())
    if out.get("errors"):
        raise SystemExit(f"GraphQL error: {out['errors']}")
    return out["data"]


QUERY = """
query($login:String!) {
  user(login:$login) {
    followers { totalCount }
    allRepos: repositories(ownerAffiliations: OWNER) { totalCount }
    ownRepos: repositories(ownerAffiliations: OWNER, isFork: false, first: 100) {
      nodes {
        stargazerCount
        forkCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      totalPullRequestContributions
      totalIssueContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount contributionLevel } }
      }
    }
  }
}
"""

u = graphql(QUERY, {"login": USER})["user"]
cc = u["contributionsCollection"]
calendar = cc["contributionCalendar"]
nodes = u["ownRepos"]["nodes"]


def esc(v):
    return html.escape(str(v), quote=True)


def svg_start(w, h, title=""):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
            f'viewBox="0 0 {w} {h}" role="img" aria-label="{esc(title)}"><title>{esc(title)}</title>')


def write(name, content):
    (ROOT / name).write_text(content, encoding="utf-8")


FONT = 'font-family="Arial,sans-serif"'

# ---------- statistics ----------
stars = sum(n["stargazerCount"] for n in nodes)
forks = sum(n["forkCount"] for n in nodes)
total_repos = u["allRepos"]["totalCount"]
followers = u["followers"]["totalCount"]
contrib = calendar["totalContributions"]
prs = cc["totalPullRequestContributions"]
issues = cc["totalIssueContributions"]
commits = cc["totalCommitContributions"]

cards = [
    ("REPOSITORIES", total_repos),
    ("FOLLOWERS", followers),
    ("STARS", stars),
    ("FORKS", forks),
    ("COMMITS · 12 MONTHS", commits),
    ("PULL REQUESTS · 12 MONTHS", prs),
    ("ISSUES · 12 MONTHS", issues),
    ("CONTRIBUTIONS · 12 MONTHS", contrib),
]
sub = ("Includes private repositories and contributions" if HAS_PAT
       else "Public data only")
s = svg_start(900, 300, "Voldemort GitHub statistics")
s += '<rect width="900" height="300" rx="18" fill="#0d1117" stroke="#30363d"/>'
s += f'<text x="36" y="45" fill="#ffffff" {FONT} font-size="24" font-weight="700">VOLDEMORT · GITHUB STATISTICS</text>'
s += f'<text x="36" y="70" fill="#8b949e" {FONT} font-size="13">{esc(sub)} · updated daily by GitHub Actions</text>'
for i, (label, value) in enumerate(cards):
    col, row = i % 4, i // 4
    x, y = 28 + col * 218, 95 + row * 95
    s += f'<rect x="{x}" y="{y}" width="200" height="75" rx="12" fill="#161b22" stroke="#30363d"/>'
    s += f'<text x="{x+14}" y="{y+28}" fill="#a855f7" {FONT} font-size="25" font-weight="700">{esc(value)}</text>'
    s += f'<text x="{x+14}" y="{y+53}" fill="#8b949e" {FONT} font-size="11">{esc(label)}</text>'
s += '</svg>'
write("github-stats.svg", s)

# ---------- trophies ----------
trophy_data = [
    ("🏆", "CONTRIBUTIONS", contrib),
    ("⭐", "STARS", stars),
    ("🚀", "PULL REQUESTS", prs),
    ("🐛", "ISSUES", issues),
    ("💻", "COMMITS", commits),
    ("📦", "REPOSITORIES", total_repos),
]
s = svg_start(900, 220, "Voldemort GitHub trophies")
s += '<rect width="900" height="220" rx="18" fill="#0d1117" stroke="#30363d"/>'
s += f'<text x="36" y="42" fill="#ffffff" {FONT} font-size="23" font-weight="700">🏆 VOLDEMORT · TROPHIES</text>'
for i, (icon, label, value) in enumerate(trophy_data):
    x = 25 + i * 145
    s += f'<rect x="{x}" y="68" width="130" height="125" rx="14" fill="#161b22" stroke="#30363d"/>'
    s += f'<text x="{x+65}" y="105" text-anchor="middle" font-size="27">{icon}</text>'
    s += f'<text x="{x+65}" y="138" text-anchor="middle" fill="#a855f7" {FONT} font-size="22" font-weight="700">{esc(value)}</text>'
    s += f'<text x="{x+65}" y="160" text-anchor="middle" fill="#8b949e" {FONT} font-size="9">{esc(label)}</text>'
s += '</svg>'
write("github-trophies.svg", s)

# ---------- contribution heatmap ----------
levels = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
fills = ["#161b22", "#3b0764", "#6d28d9", "#9333ea", "#c084fc"]
cell, gap, left, top = 11, 3, 36, 62
s = svg_start(900, 190, "Voldemort GitHub contributions")
s += '<rect width="900" height="190" rx="18" fill="#0d1117" stroke="#30363d"/>'
s += f'<text x="{left}" y="35" fill="#ffffff" {FONT} font-size="20" font-weight="700">📈 CONTRIBUTIONS · LAST 12 MONTHS</text>'
s += f'<text x="864" y="35" text-anchor="end" fill="#8b949e" {FONT} font-size="13">{esc(contrib)} contributions</text>'
for wi, week in enumerate(calendar["weeks"][-53:]):
    x = left + wi * (cell + gap)
    for di, day in enumerate(week["contributionDays"]):
        y = top + di * (cell + gap)
        lvl = levels.get(day["contributionLevel"], 0)
        s += (f'<rect x="{x}" y="{y}" width="{cell}" height="{cell}" rx="2" fill="{fills[lvl]}">'
              f'<title>{esc(day["date"])} · {esc(day["contributionCount"])} contributions</title></rect>')
s += '</svg>'
write("github-contributions.svg", s)

# ---------- top languages (by bytes of code, not by repo) ----------
bytes_by_lang = {}
for n in nodes:
    for e in n["languages"]["edges"]:
        name = e["node"]["name"]
        bytes_by_lang[name] = bytes_by_lang.get(name, 0) + e["size"]
total_bytes = sum(bytes_by_lang.values())
top = sorted(bytes_by_lang.items(), key=lambda kv: (-kv[1], kv[0]))[:6]

s = svg_start(900, 180, "Voldemort top languages")
s += '<rect width="900" height="180" rx="18" fill="#0d1117" stroke="#30363d"/>'
s += f'<text x="36" y="40" fill="#ffffff" {FONT} font-size="22" font-weight="700">🧠 TOP LANGUAGES</text>'
if top and total_bytes:
    colors = ["#a855f7", "#c084fc", "#7c3aed", "#9333ea", "#6d28d9", "#4c1d95"]
    bar_x, bar_w = 36, 828
    s += f'<clipPath id="bar"><rect x="{bar_x}" y="65" width="{bar_w}" height="14" rx="7"/></clipPath><g clip-path="url(#bar)">'
    x = float(bar_x)
    for i, (lang, size) in enumerate(top):
        w = bar_w * size / total_bytes
        s += f'<rect x="{x:.1f}" y="65" width="{w:.1f}" height="14" fill="{colors[i % len(colors)]}"/>'
        x += w
    s += '</g>'
    col_w = bar_w / 3
    for i, (lang, size) in enumerate(top):
        cx = bar_x + (i % 3) * col_w
        cy = 108 + (i // 3) * 30
        pct = 100 * size / total_bytes
        s += f'<circle cx="{cx+5:.1f}" cy="{cy-4}" r="5" fill="{colors[i % len(colors)]}"/>'
        s += f'<text x="{cx+18:.1f}" y="{cy}" fill="#ffffff" {FONT} font-size="13" font-weight="700">{esc(lang)}</text>'
        s += f'<text x="{cx+col_w-24:.1f}" y="{cy}" text-anchor="end" fill="#8b949e" {FONT} font-size="12">{pct:.1f}%</text>'
else:
    s += f'<text x="36" y="100" fill="#8b949e" {FONT} font-size="13">No language data available yet.</text>'
s += '</svg>'
write("github-languages.svg", s)

print("Generated profile assets:", f"repos={total_repos} commits={commits} contributions={contrib} private_access={HAS_PAT}")
