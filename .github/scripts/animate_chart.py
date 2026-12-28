"""Make the 3D contribution chart loop instead of animating once on load.

A band of light sweeps across the year and each column rises as it passes.
Usage: python3 animate_chart.py profile-3d.svg
"""
import math
import sys
import xml.etree.ElementTree as ET

NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", NS)
Q = "{%s}" % NS

LOOP = 12.0        # seconds for one full loop
START = 0.3        # when the sweep starts
SWEEP = 5.0        # how long the sweep takes
RISE = 0.9         # how long one column takes to rise
FALL = 11.3        # when everything drops again
OVERSHOOT = 0.08
DX, DY = 20.0, 20.0 * math.tan(math.radians(30))  # one tile step in the chart
GLOW = "#5eead4"


def loop(node, values, times):
    node.set("values", ";".join(values))
    node.set("keyTimes", ";".join(f"{t / LOOP:.4f}" for t in times))
    node.set("dur", f"{LOOP:g}s")
    node.set("repeatCount", "indefinite")


def column_times(week, weeks):
    t = START + SWEEP * week / weeks
    return [0, t, t + RISE * 0.6, t + RISE, FALL, LOOP]


def column_values(low, high):
    return [low, low, high + (high - low) * OVERSHOOT, high, high, low]


def main(path):
    tree = ET.parse(path)
    root = tree.getroot()
    calendar = root.find(Q + "g")

    # Tile positions give each tile's week and weekday.
    tiles = []
    for g in calendar.findall(Q + "g"):
        anim = g.find(Q + "animateTransform")
        if anim is not None:
            x, y = map(float, anim.get("values").split(";")[0].split())
        else:
            x, y = map(float, g.get("transform")[len("translate("):-1].split())
        tiles.append((g, anim, (x / DX + y / DY) / 2, (y / DY - x / DX) / 2))
    first_week = min(t[2] for t in tiles)
    first_day = min(t[3] for t in tiles)
    weeks = max(t[2] for t in tiles) - first_week

    for g, anim, week, _ in tiles:
        if anim is None:
            continue
        times = column_times(week - first_week, weeks)
        low, high = (tuple(map(float, v.split())) for v in anim.get("values").split(";"))
        loop(anim, [f"{low[0]:g} {y:.2f}" for y in column_values(low[1], high[1])], times)
        for side in g.iter(Q + "animate"):
            a, b = map(float, side.get("values").split(";"))
            loop(side, [f"{h:.2f}" for h in column_values(a, b)], times)

    # The sweep: a bright strip one week wide with a fading trail behind it.
    x0, y0 = DX * (first_week - first_day), DY * (first_week + first_day)
    ex, ey = x0 + weeks * DX, y0 + weeks * DY
    clip = ET.SubElement(calendar, Q + "clipPath", {"id": "floor"})
    floor = ((x0 + 18, y0 - 10.4), (ex + 36, ey), (ex + 18 - 6 * DX, ey + 6 * DY + 10.4), (x0 - 6 * DX, y0 + 6 * DY))
    ET.SubElement(clip, Q + "polygon", {"points": " ".join(f"{x:.1f},{y:.1f}" for x, y in floor)})
    stage = ET.SubElement(calendar, Q + "g", {"clip-path": "url(#floor)"})
    sweep = ET.SubElement(stage, Q + "g", {"opacity": "0"})
    for i, alpha in enumerate((0.55, 0.28, 0.18, 0.11, 0.06, 0.03)):
        ox, oy = x0 - i * DX, y0 - i * DY
        corners = ((18, -10.4), (36, 0), (36 - 6 * DX - 18, 6 * DY + 10.4), (-6 * DX, 6 * DY))
        ET.SubElement(sweep, Q + "polygon", {
            "points": " ".join(f"{ox + cx:.1f},{oy + cy:.1f}" for cx, cy in corners),
            "fill": GLOW, "fill-opacity": f"{alpha:g}",
        })
    end = START + SWEEP
    move = ET.SubElement(sweep, Q + "animateTransform", {"attributeName": "transform", "type": "translate"})
    far = f"{weeks * DX:.1f} {weeks * DY:.1f}"
    loop(move, ["0 0", "0 0", far, far], [0, START, end, LOOP])
    fade = ET.SubElement(sweep, Q + "animate", {"attributeName": "opacity"})
    loop(fade, ["0", "0", "1", "1", "0", "0"], [0, START - 0.2, START + 0.2, end - 0.1, end + 0.3, LOOP])

    # The radar grows with the sweep.
    for polygon in root.iter(Q + "polygon"):
        anim = polygon.find(Q + "animate")
        if anim is not None and anim.get("attributeName") == "points":
            small, full = anim.get("values").split(";")
            loop(anim, [small, small, full, full, small], [0, START, START + 3, FALL, LOOP])

    # The language ring turns slowly.
    for g in root.iter(Q + "g"):
        slices = [p for p in g.findall(Q + "path") if p.find(Q + "title") is not None]
        if slices:
            ET.SubElement(g, Q + "animateTransform", {
                "attributeName": "transform", "type": "rotate", "additive": "sum",
                "from": "0", "to": "360", "dur": "24s", "repeatCount": "indefinite",
            })

    tree.write(path, encoding="utf-8", xml_declaration=False)


if __name__ == "__main__":
    main(sys.argv[1])
