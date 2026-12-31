"""Draws stats_dark.svg and stats_light.svg from the GitHub API. Standard library only.

Usage: GITHUB_TOKEN=... python3 scripts/stats_card.py <login>
"""
import json, math, os, sys, urllib.request
from datetime import date
from html import escape

QUERY = """query($login:String!){user(login:$login){
 followers{totalCount} following{totalCount}
 all:repositories(ownerAffiliations:OWNER,privacy:PUBLIC){totalCount}
 repositories(first:100,ownerAffiliations:OWNER,privacy:PUBLIC,isFork:false,orderBy:{field:PUSHED_AT,direction:DESC}){nodes{
  stargazerCount languages(first:10,orderBy:{field:SIZE,direction:DESC}){edges{size node{name color}}}}}
 pullRequests{totalCount} issues{totalCount}
 repositoriesContributedTo(contributionTypes:[COMMIT,ISSUE,PULL_REQUEST,REPOSITORY]){totalCount}
 contributionsCollection{totalCommitContributions totalPullRequestContributions totalIssueContributions
  totalPullRequestReviewContributions totalRepositoryContributions
  contributionCalendar{totalContributions weeks{contributionDays{date weekday contributionCount contributionLevel}}}}}}"""

THEMES = {
    "dark": dict(bg="#161b22", tx="#c9d1d9", k="#ffa657", v="#a5d6ff", d="#8b949e", dot="#616e7f", grid="#30363d",
                 line="#58a6ff", heat=["#21262d", "#1f4e8c", "#2f78d0", "#6cb0ff", "#b6dcff"]),
    "light": dict(bg="#f6f8fa", tx="#24292f", k="#953800", v="#0a3069", d="#57606a", dot="#afb8c1", grid="#d0d7de",
                  line="#0969da", heat=["#e4e8ed", "#a5d0ff", "#54a0f5", "#1f6fd0", "#0a3069"]),
}
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
W, H, PAD = 1037, 706, 24


def fetch(login):
    req = urllib.request.Request(
        "https://api.github.com/graphql",
        json.dumps({"query": QUERY, "variables": {"login": login}}).encode(),
        {"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        body = json.load(r)
    if body.get("errors"):
        sys.exit(f"GitHub API error: {body['errors']}")
    return body["data"]["user"]


def streaks(counts):
    longest = run = 0
    for c in counts:
        run = run + 1 if c else 0
        longest = max(longest, run)
    # A day that has no contributions yet doesn't break the streak until it is over.
    current = 0
    for c in reversed(counts if counts[-1] else counts[:-1]):
        if not c:
            break
        current += 1
    return current, longest


def grade(commits, prs, issues, reviews, stars, followers):
    """Same formula as github-readme-stats. Returns (letter, share of ring filled)."""
    ex = lambda x: 1 - 2 ** -x
    ln = lambda x: x / (1 + x)
    score = (2 * ex(commits / 250) + 3 * ex(prs / 50) + ex(issues / 25) + ex(reviews / 2)
             + 4 * ln(stars / 50) + ln(followers / 10)) / 12
    top = (1 - score) * 100
    for limit, letter in zip([1, 12.5, 25, 37.5, 50, 62.5, 75, 87.5], ["S", "A+", "A", "A-", "B+", "B", "B-", "C+"]):
        if top <= limit:
            return letter, score
    return "C", score


def luminance(h):
    ch = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    r, g, b = [c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in ch]
    return .2126 * r + .7152 * g + .0722 * b


def readable(color, bg):
    """Nudge a language colour until it has 3:1 contrast with the card."""
    toward = 255 if luminance(bg) < .2 else 0
    for _ in range(20):
        a, b = sorted([luminance(color), luminance(bg)])
        if (b + .05) / (a + .05) >= 3:
            break
        color = "#" + "".join(f"{round(int(color[i:i + 2], 16) * .9 + toward * .1):02x}" for i in (1, 3, 5))
    return color


def draw(u, t):
    e = []
    cc = u["contributionsCollection"]
    cal = cc["contributionCalendar"]
    weeks = [w["contributionDays"] for w in cal["weeks"]]
    days = [d for w in weeks for d in w]
    counts = [d["contributionCount"] for d in days]

    def text(x, y, s, fill, size=13.5, anchor="start", bold=False):
        # textLength pins the width, so columns line up in whatever monospace font is installed.
        s = str(s)
        e.append(f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" text-anchor="{anchor}"'
                 + (' font-weight="bold"' if bold else "")
                 + f' textLength="{len(s) * size * .6:.1f}" lengthAdjust="spacingAndGlyphs">{escape(s)}</text>')

    def rule(x1, y1, x2, y2, color, width=1, extra=""):
        e.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" stroke="{color}" stroke-width="{width}"{extra}/>')

    def header(x, y, s, x2):
        text(x, y, s, t["tx"], 15.5, bold=True)
        rule(x + (len(s) + 1) * 9.3, y - 5, x2, y - 5, t["tx"])

    L, LR, R, RR = PAD, 352, 392, W - PAD
    mid = (L + LR) / 2
    thirds = [L + 52, mid, LR - 52]

    # ---- left: counts, streaks, radar
    header(L, 38, "- Overview", LR)
    for x, n, label in zip(thirds, [u["all"]["totalCount"], u["followers"]["totalCount"], u["following"]["totalCount"]],
                           ["Repos", "Followers", "Following"]):
        text(x, 82, n, t["v"], 26, "middle", True)
        text(x, 104, label, t["d"], 13, "middle")

    header(L, 146, "- Contribution streak", LR)
    current, longest = streaks(counts)
    for x, n, label in zip(thirds, [cal["totalContributions"], current, longest], ["Total", "Current days", "Longest days"]):
        text(x, 212, n, t["v"], 26, "middle", True)
        text(x, 260, label, t["d"], 13, "middle")
    e.append(f'<circle cx="{mid}" cy="203" r="33" fill="none" stroke="{t["grid"]}" stroke-width="4"/>')
    share = current / longest if longest else 0
    if share:
        c = 2 * math.pi * 33
        e.append(f'<circle cx="{mid}" cy="203" r="33" fill="none" stroke="{t["line"]}" stroke-width="4" '
                 f'stroke-dasharray="{c * share:.1f} {c:.1f}" transform="rotate(-90 {mid} 203)"/>')

    header(L, 304, "- Activity, last year", LR)
    axes = [("Commits", cc["totalCommitContributions"]), ("PRs", cc["totalPullRequestContributions"]),
            ("Issues", cc["totalIssueContributions"]), ("Reviews", cc["totalPullRequestReviewContributions"]),
            ("Repos", cc["totalRepositoryContributions"])]
    cx, cy, rad = mid, 506, 112
    pt = lambda i, r: (cx + r * math.sin(2 * math.pi * i / 5), cy - r * math.cos(2 * math.pi * i / 5))
    poly = lambda rs: " ".join("%.1f,%.1f" % pt(i, r) for i, r in enumerate(rs))
    for f in (.25, .5, .75, 1):
        e.append(f'<polygon points="{poly([rad * f] * 5)}" fill="none" stroke="{t["grid"]}"/>')
    for i in range(5):
        rule(cx, cy, *pt(i, rad), t["grid"])
    top = math.log1p(max(1, max(v for _, v in axes)))
    rs = [rad * math.log1p(v) / top for _, v in axes]
    e.append(f'<polygon points="{poly(rs)}" fill="{t["line"]}" fill-opacity=".2" stroke="{t["line"]}" stroke-width="2" stroke-linejoin="round"/>')
    for i, r in enumerate(rs):
        x, y = pt(i, r)
        e.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{t["line"]}" stroke="{t["bg"]}" stroke-width="2"/>')
    for (label, v), (x, y) in zip(axes, [(cx, 366), (LR - 24, 446), (cx + 72, 622), (cx - 72, 622), (L + 24, 446)]):
        text(x, y, label, t["d"], 13, "middle")
        text(x, y + 17, v, t["v"], 14, "middle", True)
    text(mid, H - PAD - 4, "log scale", t["d"], 12, "middle")

    # ---- right: last 31 days
    header(R, 38, "- Contributions, last 31 days", RR)
    last = days[-31:]
    peak = max(d["contributionCount"] for d in last)
    ymax = max(4, math.ceil(peak / 4) * 4)
    x0, x1, yb, yt = R + 32, RR - 8, 186, 66
    X = lambda i: x0 + (x1 - x0) * i / (len(last) - 1)
    Y = lambda v: yb - (yb - yt) * v / ymax
    for v in (0, ymax // 2, ymax):
        rule(x0, Y(v), x1, Y(v), t["grid"], 1, "" if v == 0 else ' stroke-dasharray="4 4"')
        text(x0 - 8, Y(v) + 4, v, t["d"], 12, "end")
    pts = [(X(i), Y(d["contributionCount"])) for i, d in enumerate(last)]
    path = "M%.1f,%.1f" % pts[0]
    for (ax, ay), (bx, by) in zip(pts, pts[1:]):
        m = (ax + bx) / 2
        path += f"C{m:.1f},{ay:.1f} {m:.1f},{by:.1f} {bx:.1f},{by:.1f}"
    e.append(f'<path d="{path}L{x1:.1f},{yb}L{x0:.1f},{yb}Z" fill="{t["line"]}" fill-opacity=".15"/>')
    e.append(f'<path d="{path}" fill="none" stroke="{t["line"]}" stroke-width="2" stroke-linejoin="round"/>')
    for (x, y), d in zip(pts, last):
        if d["contributionCount"]:
            e.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="4" fill="{t["line"]}" stroke="{t["bg"]}" stroke-width="1.5"/>')
    if peak:
        i = max(i for i, d in enumerate(last) if d["contributionCount"] == peak)
        text(min(pts[i][0], x1 - 4), pts[i][1] - 9, peak, t["v"], 13, "middle", True)
    for i in range(0, 31, 5):
        d = date.fromisoformat(last[i]["date"])
        text(X(i), yb + 18, f"{d:%b} {d.day}", t["d"], 12, "start" if i == 0 else "end" if i == 30 else "middle")

    # ---- right: year heatmap
    n = cal["totalContributions"]
    header(R, 244, f"- {n:,} contribution{'' if n == 1 else 's'} in the last year", RR)
    gx, gy, step = R + 34, 278, (RR - R - 34) / len(weeks)
    cell = step - 2
    for row, label in ((1, "Mon"), (3, "Wed"), (5, "Fri")):
        text(R, gy + row * step + cell - .5, label, t["d"], 12)
    prev, free = None, 0
    for i, w in enumerate(weeks):
        d = date.fromisoformat(w[0]["date"])
        x = gx + i * step
        if d.month != prev and x >= free and x + 22 <= RR:
            # Skip a leading partial month that would push out the next label.
            nxt = date.fromisoformat(weeks[min(i + 2, len(weeks) - 1)][0]["date"])
            if i or nxt.month == d.month:
                text(x, gy - 7, f"{d:%b}", t["d"], 12)
                free = x + 28
        prev = d.month
        for day in w:
            e.append(f'<rect x="{x:.1f}" y="{gy + day["weekday"] * step:.1f}" width="{cell:.1f}" height="{cell:.1f}" rx="2" '
                     f'fill="{t["heat"][LEVELS.index(day["contributionLevel"])]}"/>')
    ly = gy + 7 * step + 6
    text(RR, ly + 9, "More", t["d"], 12, "end")
    lx = RR - 36 - 5 * 13
    for i, c in enumerate(t["heat"]):
        e.append(f'<rect x="{lx + i * 13}" y="{ly}" width="10" height="10" rx="2" fill="{c}"/>')
    text(lx - 7, ly + 9, "Less", t["d"], 12, "end")

    # ---- right: totals and grade
    header(R, 420, "- GitHub Stats", RR)
    stars = sum(r["stargazerCount"] for r in u["repositories"]["nodes"])
    prs, issues = u["pullRequests"]["totalCount"], u["issues"]["totalCount"]
    rows = [("Stars.Earned", stars), ("Commits.LastYear", cc["totalCommitContributions"]), ("PullRequests.Total", prs),
            ("Issues.Total", issues), ("ContributedTo.LastYear", u["repositoriesContributedTo"]["totalCount"])]
    cw, cols = 13.5 * .6, 54
    for i, (k, v) in enumerate(rows):
        y, k, v = 446 + i * 22, k + ":", f"{v:,}"
        text(R, y, ".", t["dot"])
        text(R + 2 * cw, y, k, t["k"])
        text(R + (3 + len(k)) * cw, y, "." * (cols - len(k) - len(v) - 4), t["dot"])
        text(R + (cols - len(v)) * cw, y, v, t["v"])
    letter, score = grade(cc["totalCommitContributions"], prs, issues, cc["totalPullRequestReviewContributions"],
                          stars, u["followers"]["totalCount"])
    rx, ry, rr = RR - 62, 488, 46
    c = 2 * math.pi * rr
    e.append(f'<circle cx="{rx}" cy="{ry}" r="{rr}" fill="none" stroke="{t["grid"]}" stroke-width="8"/>')
    e.append(f'<circle cx="{rx}" cy="{ry}" r="{rr}" fill="none" stroke="{t["line"]}" stroke-width="8" stroke-linecap="round" '
             f'stroke-dasharray="{c * score:.1f} {c:.1f}" transform="rotate(-90 {rx} {ry})"/>')
    text(rx, ry + 10, letter, t["tx"], 28, "middle", True)

    # ---- right: languages
    header(R, 576, "- Languages in my public repos", RR)
    size, color = {}, {}
    for r in u["repositories"]["nodes"]:
        for edge in r["languages"]["edges"]:
            name = edge["node"]["name"]
            size[name] = size.get(name, 0) + edge["size"]
            color[name] = edge["node"]["color"] or "#8b949e"
    total = sum(size.values()) or 1
    bx, bw = R + 112, RR - R - 112 - 58
    for i, name in enumerate(sorted(size, key=size.get, reverse=True)[:5]):
        y, f = 590 + i * 20, size[name] / total
        text(R, y + 11, name[:13], t["tx"], 13)
        e.append(f'<rect x="{bx}" y="{y}" width="{bw}" height="12" rx="4" fill="{t["grid"]}" fill-opacity=".6"/>')
        e.append(f'<rect x="{bx}" y="{y}" width="{max(4, bw * f):.1f}" height="12" rx="4" fill="{readable(color[name], t["bg"])}"/>')
        text(RR, y + 11, f"{f:.1%}", t["v"], 13, "end")

    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="{H}" viewBox="0 0 {W} {H}" role="img" '
            f'font-family="Consolas,Menlo,\'DejaVu Sans Mono\',\'Liberation Mono\',monospace">\n<title>GitHub stats</title>\n'
            f'<rect width="{W}" height="{H}" rx="15" fill="{t["bg"]}"/>\n' + "\n".join(e) + "\n</svg>\n")


if __name__ == "__main__":
    user = fetch(sys.argv[1])
    cards = {name: draw(user, theme) for name, theme in THEMES.items()}  # draw both before writing either
    for name, svg in cards.items():
        with open(f"stats_{name}.svg", "w", encoding="utf-8") as f:
            f.write(svg)
