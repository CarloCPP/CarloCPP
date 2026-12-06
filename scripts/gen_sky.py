#!/usr/bin/env python3
"""
gen_sky.py
Builds assets/header.svg: a quiet night sky for the profile, readable without any caption.
- the stars are a year-long timeline: oldest at the left, newest beside the moon,
  one column per week, one row per weekday; only active days are drawn
  (bigger and brighter = more contributions)
- the rooftops along the bottom are lit by one small warm window per signed name
  (count only, never names)
- moon phase follows the real date
- the haze colour follows Hong Kong time of day
On any failure the existing SVG is left untouched.
"""

import argparse
import datetime as dt
import hashlib
import json
import math
import os
import re
import tempfile

W, H = 800, 180
MAX_LIGHTS = 24
MOON_X, MOON_Y = 700, 62
SYNODIC = 29.530588853
HKT = dt.timezone(dt.timedelta(hours=8))

# star band geometry: 53 week columns, 7 weekday rows
X_END, DX = 640.0, 11.5
Y0, DY = 24.0, 15.0

# rooftops: (height) per house, lit from the centre outwards
HOUSE_W, HOUSE_GAP, HOUSE_BASE = 44, 8, 178
HOUSE_HEIGHTS = [16, 20, 14, 22, 18, 15, 21, 17]
WINDOWS_PER_HOUSE = 3

# (top colour, mid colour) by Hong Kong hour
PALETTES = [
    (range(5, 9), ("#f4dccb", "#f8ebe2")),     # early morning, warm
    (range(9, 17), ("#f1ddd3", "#f7ede6")),    # day, soft
    (range(17, 20), ("#f2c9bb", "#f6dfd4")),   # dusk, peach pink
    (range(20, 24), ("#dcd3dc", "#ece6e8")),   # night, grey lilac
    (range(0, 5), ("#d3d6df", "#e8e8ec")),     # small hours, pale blue grey
]


def moon_phase(day):
    """0 = new, 0.5 = full, back to 1 = new."""
    ref = dt.date(2000, 1, 6)  # a known new moon
    return ((day - ref).days % SYNODIC) / SYNODIC


def moon_path(cx, cy, r, phase):
    k = math.cos(2 * math.pi * phase)
    rx = max(abs(k) * r, 0.01)
    waxing = phase < 0.5
    p = phase if waxing else phase - 0.5
    crescent = p < 0.25
    term_sweep = 0 if crescent else 1
    d = (f"M{cx},{cy - r} A{r},{r} 0 0 1 {cx},{cy + r} "
         f"A{rx:.2f},{r} 0 0 {term_sweep} {cx},{cy - r} Z")
    transform = "" if waxing else f' transform="translate({2 * cx} 0) scale(-1 1)"'
    return d, transform


def palette(hour):
    for hours, colours in PALETTES:
        if hour in hours:
            return colours
    return PALETTES[1][1]


def star_opacity(count):
    # active days only ever get drawn; more contributions = clearly brighter
    if count <= 0:
        return 0.12
    return round(0.55 + 0.45 * min(count, 5) / 5, 2)


def _weekday(d):
    return (d.weekday() + 1) % 7  # Sunday = 0


def star_pos(day, today):
    """Timeline position: column = week (newest at right), row = weekday, tiny stable jitter."""
    col = ((today.toordinal() - _weekday(today)) - (day.toordinal() - _weekday(day))) // 7
    h = hashlib.sha256(str(day.toordinal()).encode()).digest()
    jx = (h[0] / 255 - 0.5) * 3.0
    jy = (h[1] / 255 - 0.5) * 5.0
    return X_END - col * DX + jx, Y0 + _weekday(day) * DY + jy


def light_slots(n):
    """(house_index, window_index) for the first n lit windows, centre houses first."""
    houses = len(HOUSE_HEIGHTS)
    order = sorted(range(houses), key=lambda i: (abs(i - (houses - 1) / 2), i))
    slots = [(hi, wi) for wi in range(WINDOWS_PER_HOUSE) for hi in order]
    return slots[:n]


def build_svg(counts, signs, day, hour):
    top, mid = palette(hour)
    phase = moon_phase(day)
    mcx, mcy, mr = MOON_X, MOON_Y, 12
    d, tr = moon_path(mcx, mcy, mr, phase)
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" role="img" aria-label="">',
        '<defs><linearGradient id="h" x1="0" y1="0" x2="0" y2="1">',
        f'<stop offset="0" stop-color="{top}" stop-opacity="0.7"/>',
        f'<stop offset="0.55" stop-color="{mid}" stop-opacity="0.3"/>',
        '<stop offset="1" stop-color="#fffefc" stop-opacity="0"/></linearGradient></defs>',
        f'<rect width="{W}" height="{H}" fill="url(#h)"/>',
        f'<circle cx="{mcx}" cy="{mcy}" r="{mr}" fill="#d8b9ae" opacity="0.18"/>',
        f'<path d="{d}" fill="#d8b9ae"{tr}/>',
    ]
    # stars: one per active day, oldest left, newest beside the moon; empty days are not drawn
    n = len(counts)
    for i, c in enumerate(counts):
        if c <= 0:
            continue
        x, y = star_pos(day - dt.timedelta(days=n - 1 - i), day)
        r = 1.6 + min(c, 5) * 0.5
        anim = ""
        if i == n - 1:
            anim = '<animate attributeName="opacity" values="0.5;1;0.5" dur="4s" repeatCount="indefinite"/>'
        parts.append(f'<circle cx="{x:.1f}" cy="{y:.1f}" r="{r:.2f}" fill="#b98b7a" opacity="{star_opacity(c)}">{anim}</circle>')
    # rooftops along the bottom; each signed name lights one window
    houses = len(HOUSE_HEIGHTS)
    total_w = houses * HOUSE_W + (houses - 1) * HOUSE_GAP
    x0 = (W - total_w) / 2
    for i, h in enumerate(HOUSE_HEIGHTS):
        hx = x0 + i * (HOUSE_W + HOUSE_GAP)
        parts.append(f'<rect x="{hx:.1f}" y="{HOUSE_BASE - h}" width="{HOUSE_W}" height="{h}" rx="2" fill="#cdbab2" opacity="0.5"/>')
    lights = min(max(signs, 0), MAX_LIGHTS)
    for hi, wi in light_slots(lights):
        hx = x0 + hi * (HOUSE_W + HOUSE_GAP)
        wx = hx + 8 + wi * 12
        wy = HOUSE_BASE - HOUSE_HEIGHTS[hi] + 5
        parts.append(f'<rect x="{wx:.1f}" y="{wy}" width="6" height="7" rx="1" fill="#e7b86a" opacity="0.9"/>')
    parts.append('</svg>')
    return "\n".join(parts) + "\n"


def count_signed(readme_path):
    with open(readme_path, "r", encoding="utf-8") as f:
        content = f.read()
    m = re.search(r"<!-- SIGNED_START -->(.*?)<!-- SIGNED_END -->", content, re.S)
    return len(re.findall(r"\[@[a-zA-Z0-9-]+\]", m.group(1))) if m else 0


def atomic_write(path, text):
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(os.path.abspath(path)), prefix="sky_tmp_", text=True)
    try:
        with open(fd, "w", encoding="utf-8") as f:
            f.write(text)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--counts", required=True, help="JSON file: list of daily contribution counts, oldest first")
    ap.add_argument("--readme", default=None)
    ap.add_argument("--signs", type=int, default=None)
    ap.add_argument("--out", required=True)
    ap.add_argument("--hour", type=int, default=None)
    args = ap.parse_args()

    with open(args.counts, "r", encoding="utf-8") as f:
        counts = [int(x) for x in json.load(f)][-365:]
    signs = args.signs if args.signs is not None else count_signed(args.readme)
    now = dt.datetime.now(HKT)
    hour = args.hour if args.hour is not None else now.hour
    svg = build_svg(counts, signs, now.date(), hour)
    atomic_write(args.out, svg)
    active = sum(1 for c in counts if c > 0)
    print(f"sky: {active} stars from {len(counts)} days, {min(signs, MAX_LIGHTS)} lights, hour {hour}")


if __name__ == "__main__":
    main()
