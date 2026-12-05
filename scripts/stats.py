"""Builds the profile stat cards (assets/stats.svg, langs.svg, activity.svg)
from the GitHub GraphQL API. Standard library only; the token comes from the
GITHUB_TOKEN environment variable and is never printed."""
import json
import os
import sys
import urllib.request
from xml.sax.saxutils import escape

USER = os.environ.get("GH_USER", "akmshamimulislam")
TOKEN = os.environ.get("GITHUB_TOKEN")
OUT = os.path.join(os.path.dirname(__file__), "..", "assets")

QUERY = """
query($login: String!) {
  user(login: $login) {
    followers { totalCount }
    pullRequests { totalCount }
    issues { totalCount }
    repositories(first: 100, ownerAffiliations: OWNER, privacy: PUBLIC) {
      totalCount
      nodes {
        isFork
        stargazerCount
        languages(first: 10, orderBy: {field: SIZE, direction: DESC}) {
          edges { size node { name color } }
        }
      }
    }
    contributionsCollection {
      totalCommitContributions
      contributionCalendar {
        totalContributions
        weeks { contributionDays { date contributionCount } }
      }
    }
  }
}
"""

STYLE = """<style>
.bg{fill:#ffffff;stroke:#e5e7eb}.t{fill:#111827}.d{fill:#57606a}.g{fill:#16a34a}.gs{stroke:#16a34a}.ga{fill:#16a34a;fill-opacity:.12}.grid{stroke:#eaeef2}
@media (prefers-color-scheme: dark){.bg{fill:#0d1117;stroke:#30363d}.t{fill:#f0f6fc}.d{fill:#8b949e}.g{fill:#3fb950}.gs{stroke:#3fb950}.ga{fill:#3fb950;fill-opacity:.15}.grid{stroke:#21262d}}
text{font-family:-apple-system,"Segoe UI",Helvetica,Arial,sans-serif}
</style>"""


def fetch():
    if not TOKEN:
        sys.exit("GITHUB_TOKEN is not set")
    body = json.dumps({"query": QUERY, "variables": {"login": USER}}).encode()
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        data=body,
        headers={"Authorization": f"bearer {TOKEN}", "Content-Type": "application/json",
                 "User-Agent": "profile-stats"},
    )
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    if "errors" in data:
        sys.exit("GraphQL error: " + "; ".join(e.get("message", "") for e in data["errors"]))
    return data["data"]["user"]


def card(w, h, inner):
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" viewBox="0 0 {w} {h}">'
            f'{STYLE}<rect class="bg" x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="12" stroke-width="1"/>'
            f'{inner}</svg>')


def stats_svg(u):
    repos = [r for r in u["repositories"]["nodes"] if not r["isFork"]]
    cc = u["contributionsCollection"]
    rows = [
        ("Contributions (last year)", cc["contributionCalendar"]["totalContributions"]),
        ("Commits (last year)", cc["totalCommitContributions"]),
        ("Public repositories", len(repos)),
        ("Pull requests", u["pullRequests"]["totalCount"]),
        ("Stars earned", sum(r["stargazerCount"] for r in repos)),
    ]
    inner = '<text class="t" x="24" y="38" font-size="16" font-weight="600">GitHub stats</text>'
    for i, (label, val) in enumerate(rows):
        y = 72 + i * 26
        inner += (f'<circle class="g" cx="29" cy="{y-5}" r="4"/>'
                  f'<text class="d" x="42" y="{y}" font-size="13">{escape(label)}</text>'
                  f'<text class="t" x="376" y="{y}" font-size="13" font-weight="600" text-anchor="end">{int(val)}</text>')
    return card(400, 200, inner)


def langs_svg(u):
    totals, colors = {}, {}
    for r in u["repositories"]["nodes"]:
        if r["isFork"]:
            continue
        for e in r["languages"]["edges"]:
            n = e["node"]["name"]
            totals[n] = totals.get(n, 0) + e["size"]
            colors[n] = e["node"]["color"] or "#8b949e"
    top = sorted(totals.items(), key=lambda kv: -kv[1])[:6]
    total = sum(v for _, v in top) or 1
    inner = '<text class="t" x="24" y="38" font-size="16" font-weight="600">Top languages</text>'
    x = 24.0
    inner += '<clipPath id="c"><rect x="24" y="56" width="352" height="10" rx="5"/></clipPath><g clip-path="url(#c)">'
    for name, v in top:
        w = 352 * v / total
        inner += f'<rect x="{x:.2f}" y="56" width="{w:.2f}" height="10" fill="{escape(colors[name])}"/>'
        x += w
    inner += "</g>"
    for i, (name, v) in enumerate(top):
        cx = 24 + (i % 2) * 176
        y = 100 + (i // 2) * 28
        inner += (f'<circle cx="{cx+5}" cy="{y-4}" r="5" fill="{escape(colors[name])}"/>'
                  f'<text class="d" x="{cx+16}" y="{y}" font-size="13">{escape(name)} '
                  f'<tspan class="t">{100*v/total:.1f}%</tspan></text>')
    if not top:
        inner += '<text class="d" x="24" y="100" font-size="13">No language data yet</text>'
    return card(400, 200, inner)


def activity_svg(u):
    days = [d for w in u["contributionsCollection"]["contributionCalendar"]["weeks"]
            for d in w["contributionDays"]][-31:]
    W, H, L, R, T, B = 820, 220, 40, 20, 56, 36
    top_day = max([d["contributionCount"] for d in days] + [1])
    peak = -(-top_day // 4) * 4  # round up to a multiple of 4 so grid labels are whole numbers
    pw, ph = W - L - R, H - T - B
    pts = [(L + pw * i / max(len(days) - 1, 1), T + ph * (1 - d["contributionCount"] / peak))
           for i, d in enumerate(days)]
    line = " ".join(f"{x:.1f},{y:.1f}" for x, y in pts)
    area = f"{L},{T+ph} {line} {L+pw},{T+ph}"
    inner = ('<text class="t" x="24" y="34" font-size="16" font-weight="600">Contributions, last 31 days</text>')
    for k in range(5):
        y = T + ph * k / 4
        inner += (f'<line class="grid" x1="{L}" y1="{y:.1f}" x2="{L+pw}" y2="{y:.1f}" stroke-width="1"/>'
                  f'<text class="d" x="{L-8}" y="{y+4:.1f}" font-size="10" text-anchor="end">{peak*(4-k)//4}</text>')
    inner += f'<polygon class="ga" points="{area}"/>'
    inner += f'<polyline class="gs" points="{line}" fill="none" stroke-width="2.5" stroke-linejoin="round"/>'
    for (x, y), d in zip(pts, days):
        inner += f'<circle class="g" cx="{x:.1f}" cy="{y:.1f}" r="3"><title>{escape(d["date"])}: {int(d["contributionCount"])}</title></circle>'
    for i in (0, len(days) // 2, len(days) - 1):
        x, _ = pts[i]
        inner += f'<text class="d" x="{x:.1f}" y="{H-12}" font-size="10" text-anchor="middle">{escape(days[i]["date"][5:])}</text>'
    return card(W, H, inner)


def main():
    u = fetch()
    os.makedirs(OUT, exist_ok=True)
    for name, fn in (("stats.svg", stats_svg), ("langs.svg", langs_svg), ("activity.svg", activity_svg)):
        with open(os.path.join(OUT, name), "w", encoding="utf-8") as f:
            f.write(fn(u))
        print("wrote", name)


if __name__ == "__main__":
    main()
