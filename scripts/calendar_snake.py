"""Build the README animation and update the offline game from the same calendar."""
import argparse
import calendar
import datetime as dt
import json
import os
from pathlib import Path
import re
import urllib.request

from pixels import label

ROOT = Path(__file__).resolve().parents[1]
GAME = ROOT / "snake.html"
SVG = ROOT / "assets/snake.svg"
DATA = re.compile(r"^const calendar = (.+);$", re.M)
LEVELS = ["NONE", "FIRST_QUARTILE", "SECOND_QUARTILE", "THIRD_QUARTILE", "FOURTH_QUARTILE"]
GREENS = ["#282855", "#146c4a", "#11a75b", "#39dc74", "#9fff86"]
PITCH = 19


def fetch_calendar():
    query = """
    query {
      user(login: "Binit08") {
        contributionsCollection {
          contributionCalendar {
            totalContributions
            weeks { contributionDays { date contributionLevel } }
          }
        }
      }
    }"""
    request = urllib.request.Request(
        "https://api.github.com/graphql",
        data=json.dumps({"query": query}).encode(),
        headers={"Authorization": "Bearer " + os.environ["GITHUB_TOKEN"],
                 "Content-Type": "application/json", "User-Agent": "profile-calendar"},
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        result = json.load(response)
    if result.get("errors"):
        raise ValueError(result["errors"])
    activity = result["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    days = [day for week in activity["weeks"] for day in week["contributionDays"]]
    dates = [dt.date.fromisoformat(day["date"]) for day in days]
    if not 365 <= len(days) <= 372 or (dates[-1] - dates[0]).days != len(days) - 1:
        raise ValueError("Incomplete calendar. Keeping the previous board.")
    return dict(start=days[0]["date"], total=activity["totalContributions"],
                levels="".join(str(LEVELS.index(day["contributionLevel"])) for day in days))


def route(columns):
    """Shortest column-by-column sweep. Each move covers a new square.

    At each week, consider all entry and exit rows that cover every green day.
    Add a bend on long empty stretches to keep the snake moving vertically.
    """
    paths = {row: [] for row in range(7)}
    for x, week in enumerate(columns):
        food = [i for i, level in enumerate(week) if level > 0]
        if x == 0:
            food = [0, 6]
        elif not food and x % 5 == 0:
            food = [1 if x % 10 == 0 else 5]
        best = {}
        for start, path in paths.items():
            for end in range(7):
                lo, hi = sorted((start, end))
                if food and (lo > min(food) or hi < max(food)):
                    continue
                step = 1 if start <= end else -1
                if end not in best or len(path) + hi - lo + 1 < len(best[end]):
                    best[end] = path + [(x, y) for y in range(start, end + step, step)]
        paths = best
    return min(paths.values(), key=len)


def rect(x, y, w, h, color, extra=""):
    return f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{color}" {extra}/>'


def position(x, y, width):
    return (1080 - width * PITCH) // 2 + x * PITCH + 9, 110 + y * PITCH


def animation(name, changes, length):
    # SVGs loaded as images can use CSS animation without scripts or external files.
    frames = "".join(f"{100*t/length:.4f}%{{{style}}}" for t, style in changes)
    return f"@keyframes {name}{{{frames}}}"


def render(data):
    start = dt.date.fromisoformat(data["start"])
    offset = (start.weekday() + 1) % 7
    days = [-1] * offset + list(map(int, data["levels"]))
    weeks = [days[i:i+7] for i in range(0, len(days), 7)]
    width = len(weeks)
    path = route(weeks)
    food = {(x, y): level for x, week in enumerate(weeks) for y, level in enumerate(week) if level > 0}
    body = ["#ffda58", "#ffc34d", "#ffac49", "#ff9548", "#ff814f", "#ff6c5d",
            "#ff5a73", "#f64d89", "#db439a", "#ab42a7"]
    # Enter and leave through the sides. The pause lets the full board reappear.
    moves = [(-2, path[0][1])] + path + [(width+1, path[-1][1])]
    frames = len(moves) + len(body) + 18
    tick = max(.078, min(.145, 24 / frames))
    lead = min([i for i, cell in enumerate(moves) if cell in food] + [9]) - 1
    rules = [f".anim{{animation:{tick * frames:.4f}s steps(1,end) {-lead*tick:.4f}s infinite both;}}"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" '
        'viewBox="0 0 1080 298" width="1080" height="298" role="img" shape-rendering="crispEdges">',
        f'<title>Contribution Snake • {data["total"]:,} contributions on {len(food)} active days</title>',
        f'<defs><clipPath id="board"><rect x="{(1080-width*PITCH)//2-3}" y="94" width="{width*PITCH+6}" height="148"/></clipPath>',
        '<clipPath id="counter"><rect width="66" height="28"/></clipPath>',
    ]
    for digit in range(10):
        parts.append(f'<g id="n{digit}">{label(str(digit), 0, 0, 3.5, "#71ffe0", bold=True)}</g>')
    parts += [
        '</defs>', rect(0, 0, 1080, 298, "#100f2e"),
        rect(0, 0, 1080, 61, "#1e1945"), rect(0, 60, 1080, 3, "#493278"),
        # Handheld controller with two buttons.
        '<path fill="#b5a4ff" d="M34 17h12v3h16v-3h12v4h4v5h3v20h-3v3h-8v-4h-4v-5H42v5h-4v4h-8v-3h-3V26h3v-5h4z"/>',
        '<path fill="#201944" d="M37 23h5v5h5v5h-5v5h-5v-5h-5v-5h5z"/>',
        rect(61, 30, 6, 6, "#df356e"), rect(69, 24, 6, 6, "#ffbe45"),
        label("CONTRIBUTION SNAKE", 101, 20, 3.3, "#ffdb75", bold=True),
        label("SCORE", 782, 23, 2.4, "#c5baff", bold=True),
        label(f"/ {len(food):03}", 1047, 22, 2.65, "#c5baff", "end"),
    ]
    # Reuse the ten glyphs for the rolling score.
    hits = [(i, cell) for i, cell in enumerate(moves) if cell in food]
    parts.append('<g transform="translate(881 19)" clip-path="url(#counter)">')
    for j, power in enumerate([100, 10, 1]):
        changes = [(0, "transform:translateY(0)")]
        for score, (frame, cell) in enumerate(hits, 1):
            if score % power == 0:
                changes.append((frame, f"transform:translateY(-{score // power % 10 * 32}px)"))
        changes.append((frames-8, "transform:translateY(0)"))
        rules += [animation(f"score{j}", changes, frames), f".score{j}{{animation-name:score{j}}}"]
        parts.append(f'<g class="anim score{j}">')
        for n in range(10):
            parts.append(f'<use xlink:href="#n{n}" x="{j*23+1}" y="{2+n*32}"/>')
        parts.append('</g>')
    parts.append('</g>')
    previous = -10
    for i, level in enumerate(days):
        if level < 0:
            continue
        col, row = divmod(i, 7)
        x, y = position(col, row, width)
        date = start + dt.timedelta(days=i-offset)
        if date.day == 1 and col - previous >= 3 and col <= width - 2:
            parts.append(label(calendar.month_abbr[date.month], x-7, 78, 1.9, "#b5addf"))
            previous = col
        parts.append(rect(x-7, y-7, 15, 15, GREENS[0], 'rx="2"'))
    for frame, (col, row) in hits:
        x, y = position(col, row, width)
        rules.append(animation(f"eat{frame}", [(0, "opacity:1"), (frame, "opacity:0"),
                                                (frames-8, "opacity:1")], frames))
        rules.append(f".c{frame}{{animation-name:eat{frame}}}")
        parts.append(rect(x-7, y-7, 15, 15, GREENS[food[col, row]], f'rx="2" class="anim c{frame}"'))

    xy = [position(*cell, width) for cell in moves]
    rules += [animation("travel", [(i, f"transform:translate({x}px,{y}px)") for i, (x, y) in enumerate(xy)], frames),
              ".segment{animation-name:travel}"]
    facing = [0] + [90 * (b[1] - a[1]) for a, b in zip(moves, moves[1:])]
    rules += [animation("face", [(i, f"transform:rotate({a}deg)") for i, a in enumerate(facing)], frames),
              ".head{animation-name:face}"]
    # Prefer an unoccupied stretch for the static, reduced-motion illustration.
    still = min(range(len(body), len(path)+1),
                key=lambda k: sum(cell in food for cell in moves[k-len(body)+1:k+1]))
    parts.append('<g clip-path="url(#board)">')
    for index in reversed(range(len(body))):
        x, y = xy[still-index]
        delay = (index-lead)*tick
        parts.append(f'<g class="anim segment" transform="translate({x} {y})" style="animation-delay:{delay:.4f}s">')
        if index == 0:
            parts += [f'<g class="anim head" transform="rotate({facing[still]})">',
                      '<path fill="#ff536f" d="M9 -1h6v-2h3v2h-2v3h2v2h-3V2H9z"/>',
                      rect(-10, -11, 22, 23, "#18092e", 'rx="5"'),
                      rect(-9, -10, 20, 21, "#ff9b3c", 'rx="4"'),
                      rect(-9, -10, 20, 18, "#ffe46f", 'rx="4"'),
                      rect(-2, -9, 8, 7, "#fffbe7"), rect(-2, 2, 8, 7, "#fffbe7"),
                      rect(2, -8, 5, 5, "#1a1236"), rect(2, 3, 5, 5, "#1a1236"), '</g>']
        else:
            r = 9 - max(0, index-6)
            parts += [rect(-r, -r, 2*r+1, 2*r+1, body[index], 'rx="4"'),
                      rect(2-r, 2-r, r, 3, "#fff8c4", 'opacity=".52"')]
        parts.append('</g>')
    parts += ['</g>', rect(29, 248, 1022, 2, "#312858"),
              label(str(data['total']), 36, 266, 2.35, "#71ffe0", bold=True),
              label("CONTRIBUTIONS", 47+len(str(data['total']))*14, 267, 2.05, "#c9bdf2"),
              label(f"{len(food)} ACTIVE DAYS", 539, 267, 2.05, "#c9bdf2", "middle"),
              label("LESS", 806, 268, 1.8, "#afa6d9"), label("MORE", 1046, 268, 1.8, "#afa6d9", "end")]
    for i, color in enumerate(GREENS):
        parts.append(rect(863 + i*25, 265, 18, 18, color, 'rx="2"'))
    parts += ["<style>@media (prefers-reduced-motion:no-preference){", *rules, "}</style>", "</svg>"]
    return "\n".join(parts) + "\n"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Get fresh GitHub data using GITHUB_TOKEN")
    args = parser.parse_args()
    html = GAME.read_text(encoding="utf-8")
    current = DATA.search(html)
    if not current:
        raise ValueError("Missing calendar in snake.html")
    data = fetch_calendar() if args.refresh else json.loads(current[1])
    svg = render(data)
    SVG.write_text(svg, encoding="utf-8")
    if args.refresh:
        GAME.write_text(DATA.sub("const calendar = " + json.dumps(data) + ";", html), encoding="utf-8")


if __name__ == "__main__":
    main()
