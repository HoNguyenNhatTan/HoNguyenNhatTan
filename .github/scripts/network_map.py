"""Draw the past year of contributions as an animated network scan.

Every day is a host. A packet leaves the firewall, pings each active day in
order and links them together, while hostile packets are stopped at the firewall.

Usage: python3 network_map.py out.svg          (needs GITHUB_TOKEN and USERNAME)
       python3 network_map.py out.svg days.json  (offline, for previews)
"""
import json
import math
import os
import sys
import urllib.request
import xml.dom.minidom
from datetime import date

LOOP, FIRST, LAST, FADE = 18.0, 1.6, 12.6, 17.2   # seconds
MAX_LOG = 24                                      # most hops shown in the log line
LEFT, TOP, STEP_X, STEP_Y = 128, 132, 13.75, 17
WALL = (62, TOP + 3 * STEP_Y)
SIZES = {1: 3.8, 2: 4.8, 3: 5.8, 4: 6.8}
COLORS = {1: "#26a899", 2: "#2dd4bf", 3: "#5eead4", 4: "#99f6e4"}
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()
LEVELS = {"NONE": 0, "FIRST_QUARTILE": 1, "SECOND_QUARTILE": 2, "THIRD_QUARTILE": 3, "FOURTH_QUARTILE": 4}
QUERY = """query($login: String!) { user(login: $login) { contributionsCollection { contributionCalendar {
  weeks { contributionDays { date contributionCount contributionLevel } } } } } }"""


def fetch_days():
    body = json.dumps({"query": QUERY, "variables": {"login": os.environ["USERNAME"]}}).encode()
    request = urllib.request.Request("https://api.github.com/graphql", data=body, headers={
        "Authorization": "Bearer " + os.environ["GITHUB_TOKEN"], "Content-Type": "application/json"})
    with urllib.request.urlopen(request, timeout=30) as response:
        reply = json.load(response)
    if reply.get("errors"):
        raise SystemExit(f"GitHub API error: {reply['errors']}")
    weeks = reply["data"]["user"]["contributionsCollection"]["contributionCalendar"]["weeks"]
    return [{"date": d["date"], "count": d["contributionCount"], "level": LEVELS[d["contributionLevel"]]}
            for week in weeks for d in week["contributionDays"]]


def key(*times):
    return ";".join(f"{min(max(t / LOOP, 0), 1):.4f}" for t in times)


def animate(attribute, values, times, extra=""):
    return (f'<animate attributeName="{attribute}" values="{";".join(map(str, values))}" keyTimes="{key(*times)}" '
            f'dur="{LOOP:g}s" repeatCount="indefinite"{extra}/>')


def visible(start, end=None):
    """Opacity track: hidden, shown from start, hidden again at end."""
    if end is None:
        return animate("opacity", [0, 0, 1, 1, 0, 0], [0, start, start + .15, FADE, FADE + .5, LOOP])
    return animate("opacity", [0, 1, 0, 0], [0, start, end, LOOP], ' calcMode="discrete"')


def plural(n):
    return f"{n} contribution" + ("" if n == 1 else "s")


def nice(iso):
    d = date.fromisoformat(iso)
    return f"{d.day:02d} {MONTHS[d.month - 1]}"


def draw(days):
    days = sorted(days, key=lambda d: d["date"])
    first = date.fromisoformat(days[0]["date"])
    offset = (first.weekday() + 1) % 7            # weeks start on Sunday
    for i, d in enumerate(days):
        week, row = divmod(i + offset, 7)
        d["x"], d["y"], d["row"] = round(LEFT + week * STEP_X, 1), TOP + row * STEP_Y, row
    active = [d for d in days if d["count"]]
    total = sum(d["count"] for d in active)

    # Hop times: longer jumps take a little longer.
    points = [WALL] + [(d["x"], d["y"]) for d in active]
    lengths = [math.dist(a, b) for a, b in zip(points, points[1:])]
    weights = [6 + math.sqrt(n) for n in lengths]
    clock, reach, hops, along = FIRST, 0.0, [], []
    for n, w in zip(lengths, weights):
        clock += (LAST - FIRST) * w / sum(weights)
        reach += n
        hops.append(clock)
        along.append(reach)

    out = []
    hosts = "".join(f'<circle cx="{d["x"]}" cy="{d["y"]}" r="2"/>' for d in days)
    out.append(f'<g fill="#2f4569">{hosts}</g>')

    labels, last_x = [], -99
    for d in days:
        if d["date"].endswith("-01") and d["x"] - last_x > 34 and d["x"] < 840:
            labels.append(f'<text x="{d["x"]}" y="{TOP - 18}">{MONTHS[int(d["date"][5:7]) - 1]}</text>')
            last_x = d["x"]
    out.append(f'<g class="small">{"".join(labels)}</g>')

    if active:
        route = "M" + "L".join(f"{x} {y}" for x, y in points)
        times = [0, FIRST] + hops + [LOOP]
        left = [f"{reach:.1f}"] * 2 + [f"{reach - a:.1f}" for a in along] + ["0"]
        out.append(f'<path d="{route}" fill="none" stroke="#2dd4bf" stroke-opacity=".6" stroke-width="1.5" stroke-linejoin="round" '
                   f'stroke-dasharray="{reach:.1f}">{animate("stroke-dashoffset", left, times)}'
                   f'{animate("opacity", [1, 1, 0, 0], [0, FADE, FADE + .5, LOOP])}</path>')
        for d, t in zip(active, hops):
            r, color = SIZES[d["level"]], COLORS[d["level"]]
            out.append(f'<circle cx="{d["x"]}" cy="{d["y"]}" r="{r}" fill="{color}">{visible(t)}</circle>')
            out.append(f'<circle cx="{d["x"]}" cy="{d["y"]}" r="{r}" fill="none" stroke="{color}" stroke-width="1.5" opacity="0">'
                       f'{animate("r", [r, r, r + 13, r + 13], [0, t, t + .9, LOOP])}'
                       f'{animate("opacity", [0, 0, .9, 0, 0], [0, t, t + .02, t + .9, LOOP])}</circle>')
        spots = ["0", "0"] + [f"{a / reach:.4f}" for a in along] + ["1"]
        out.append(f'<g opacity="0"><circle r="9" fill="#fbbf24" fill-opacity=".25"/><circle r="4" fill="#fbbf24"/>'
                   f'<animateMotion path="{route}" calcMode="linear" keyPoints="{";".join(spots)}" keyTimes="{key(*times)}" '
                   f'dur="{LOOP:g}s" repeatCount="indefinite"/>'
                   f'{animate("opacity", [0, 0, 1, 1, 0, 0], [0, FIRST - .3, FIRST, hops[-1] + .3, hops[-1] + .8, LOOP])}</g>')

    # Hostile packets hit the firewall and are dropped.
    x, y = WALL
    for hit in (1.0, 5.2, 9.4, 14.2):
        out.append(f'<circle cx="8" cy="{y}" r="4.5" fill="#fb7185" opacity="0">'
                   f'{animate("cx", [8, 8, x - 25, x - 25], [0, hit - .8, hit, LOOP])}'
                   f'{animate("opacity", [0, 0, 1, 1, 0, 0], [0, hit - .8, hit - .7, hit, hit + .25, LOOP])}</circle>')
        out.append(f'<rect x="{x - 25}" y="{y - 25}" width="50" height="50" rx="11" fill="none" stroke="#fb7185" stroke-width="3" opacity="0">'
                   f'{animate("opacity", [0, 0, 1, 0, 0], [0, hit - .05, hit + .05, hit + .8, LOOP])}</rect>')
    out.append(f'<rect x="{x - 21}" y="{y - 21}" width="42" height="42" rx="8" fill="#13203a" stroke="#4a6390" stroke-width="1.5"/>'
               f'<path d="M{x} {y - 13}l11 4v8c0 7-5 11-11 14c-6-3-11-7-11-14v-8z" fill="none" stroke="#dbe6f5" stroke-width="1.8" stroke-linejoin="round"/>'
               f'<text class="small" x="{x}" y="{y + 40}" text-anchor="middle">firewall</text>')

    # Log line: one entry per hop, then the summary.
    log_y = 280
    if active:
        gap = max(1, math.ceil(len(active) / MAX_LOG))   # skip evenly when the year is busy
        keep = range(0, len(active), gap)
        starts = [hops[i] for i in keep]
        for i, start, end in zip(keep, starts, starts[1:] + [LAST + .7]):
            out.append(f'<text x="24" y="{log_y}" fill="#c3d0e3" opacity="0">reply from <tspan fill="#fbbf24">{nice(active[i]["date"])}</tspan>: '
                       f'{plural(active[i]["count"])}{visible(start, end)}</text>')
        summary = f'scan complete: {len(active)} active day{"" if len(active) == 1 else "s"}, {plural(total)} in the last year'
        out.append(f'<text x="24" y="{log_y}" fill="#c3d0e3"><tspan fill="#4ade80">●</tspan> {summary}{visible(LAST + .7)}</text>')
    else:
        summary = "scan complete: no active days yet"
        out.append(f'<text x="24" y="{log_y}" fill="#c3d0e3">{summary}</text>')

    body = "\n  ".join(out)
    return f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 880 304" role="img" aria-labelledby="t d">
  <title id="t">My GitHub contributions as a network scan</title>
  <desc id="d">{summary}</desc>
  <style>
    text{{font-family:ui-monospace,SFMono-Regular,Consolas,Menlo,"DejaVu Sans Mono",monospace;font-size:17px}}
    .small{{font-size:13px;fill:#93a7c1}} .small text{{font-size:13px;fill:#93a7c1}}
  </style>
  <rect width="880" height="304" rx="12" fill="#0c1528"/>
  <path d="M0 42V12A12 12 0 0 1 12 0H868A12 12 0 0 1 880 12V42Z" fill="#16233d"/>
  <text x="24" y="27" style="font-size:16px" fill="#c3d0e3">honguyennhattan@lab: ~/contributions</text>
  <circle cx="852" cy="21" r="5" fill="#4ade80"><animate attributeName="opacity" values="1;.25;1" dur="1.6s" repeatCount="indefinite"/></circle>
  <text x="24" y="76"><tspan fill="#5eead4">$</tspan><tspan fill="#f1f6fd"> ./scan --last-year</tspan></text>
  <text class="small" x="856" y="76" text-anchor="end">bigger node = more contributions</text>
  {body}
</svg>
'''


if __name__ == "__main__":
    if len(sys.argv) > 2:
        with open(sys.argv[2], encoding="utf-8") as f:
            data = json.load(f)
    else:
        data = fetch_days()
    svg = draw(data)
    xml.dom.minidom.parseString(svg.encode("utf-8"))
    with open(sys.argv[1], "w", encoding="utf-8", newline="\n") as f:
        f.write(svg)
