#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
wheel.py — render a natal chart wheel from chart.py's JSON.

    python chart.py --date 2000-06-15 --time 09:15 --utc-offset 0 \
                    --lat 51.51 --lon -0.13 --json chart.json
    python wheel.py chart.json chart.png

Requires Pillow (`pip install pillow`). Optional: everything else in this
skill runs on the standard library alone, so the chart still computes without it.

Conventions
  Longitude increases counter-clockwise; the Ascendant sits at 9 o'clock and
  the Midheaven at 12 o'clock — the usual Western wheel layout.

Entertainment only. Not prediction, not advice.
"""

import argparse
import json
import math
import os
import sys

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:  # pragma: no cover
    sys.stderr.write("wheel.py needs Pillow:  pip install pillow\n"
                     "chart.py works without it — only the picture needs it.\n")
    raise SystemExit(1)

SIGNS = ["白羊", "金牛", "双子", "巨蟹", "狮子", "处女",
         "天秤", "天蝎", "射手", "摩羯", "水瓶", "双鱼"]
SIGN_EN = ["Ari", "Tau", "Gem", "Can", "Leo", "Vir", "Lib", "Sco", "Sag", "Cap", "Aqu", "Pis"]

GLYPH = {"Sun": "日", "Moon": "月", "Mercury": "水", "Venus": "金", "Mars": "火",
         "Jupiter": "木", "Saturn": "土", "Uranus": "天", "Neptune": "海", "Pluto": "冥"}
BODY_ORDER = ["Sun", "Moon", "Mercury", "Venus", "Mars",
              "Jupiter", "Saturn", "Uranus", "Neptune", "Pluto"]

ASPECT_STYLE = {"conjunction": ("#d4af37", 3), "sextile": ("#4c86c9", 2),
                "square": ("#c0554a", 3), "trine": ("#3f9f6c", 3),
                "opposition": ("#9a6cc4", 3)}
ASPECT_LEGEND = [("合 0°", "conjunction"), ("六合 60°", "sextile"), ("刑 90°", "square"),
                 ("三合 120°", "trine"), ("冲 180°", "opposition")]

THEME = {
    "bg": "#0b1120", "band": "#141d33", "band2": "#0f1626", "ring": "#2f3d59",
    "ink": "#e6e2d6", "gold": "#c9a227", "dim": "#8b9bbd", "deg": "#9fb0d0",
    "cusp_major": "#3a4a6b", "cusp_minor": "#252f47", "house_no": "#66748f",
    "planet_bg": "#1b2440",
}

FONT_CANDIDATES = [
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/msyhbd.ttc",
    "C:/Windows/Fonts/simhei.ttf",
    "C:/Windows/Fonts/simsun.ttc",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-microhei.ttc",
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
]


def find_font():
    for path in FONT_CANDIDATES:
        if os.path.exists(path):
            return path
    return None


def load_font(path, size):
    if path is None:
        return ImageFont.load_default()
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def fmt_deg(lon):
    d = lon % 30
    return f"{int(d)}°{int(round((d % 1) * 60)):02d}'"


def sign_label(lon):
    idx = int((lon % 360) // 30)
    return f"{SIGNS[idx]}{SIGN_EN[idx]}"


def render(chart, out_path, size=1500, show_aspects=True):
    W = H = size
    cx = cy = size / 2.0
    sc = size / 1500.0                      # scale for a 1500px reference layout
    t = THEME
    font_path = find_font()

    f_sign = load_font(font_path, max(10, int(31 * sc)))
    f_house = load_font(font_path, max(9, int(25 * sc)))
    f_small = load_font(font_path, max(8, int(21 * sc)))
    f_planet = load_font(font_path, max(10, int(36 * sc)))
    f_tiny = load_font(font_path, max(7, int(17 * sc)))

    asc = chart["positions"]["Ascendant"]["lon"]
    mc = chart["positions"]["MC"]["lon"]
    ic = (mc + 180) % 360
    dsc = (asc + 180) % 360
    cusps = chart["cusps"]

    r_out, r_in = 700 * sc, 618 * sc
    r_house, r_planet, r_core = 556 * sc, 470 * sc, 388 * sc

    img = Image.new("RGB", (W, H), t["bg"])
    d = ImageDraw.Draw(img)

    def scr(lon):
        """math angle (CCW, 0 = east) for a longitude, ASC at 180 deg."""
        return (180.0 + (lon - asc)) % 360.0

    def pt(r, lon):
        a = math.radians(scr(lon))
        return cx + r * math.cos(a), cy - r * math.sin(a)

    def pta(r, ang):
        a = math.radians(ang)
        return cx + r * math.cos(a), cy - r * math.sin(a)

    def box(r):
        return [cx - r, cy - r, cx + r, cy + r]

    # --- rings
    d.ellipse(box(r_out), fill=t["band"], outline=t["ring"], width=max(1, int(2 * sc)))
    for i in range(12):
        lon0, lon1 = i * 30.0, (i + 1) * 30.0
        if i % 2 == 0:
            # PIL arc angles run clockwise from 3 o'clock, so negate
            d.pieslice(box(r_out), -scr(lon1), -scr(lon0), fill=t["band2"])
    d.ellipse(box(r_out), outline=t["ring"], width=max(1, int(2 * sc)))
    d.ellipse(box(r_in), fill=t["bg"], outline=t["ring"], width=max(1, int(2 * sc)))

    # --- degree ticks every 5 deg on the inner edge of the sign band
    for k in range(72):
        lon = k * 5.0
        length = 14 * sc if k % 6 else 22 * sc
        strong = (k % 6 == 0)
        d.line([pt(r_in, lon), pt(r_in - length, lon)],
               fill=t["gold"] if strong else t["cusp_minor"],
               width=max(1, int((2 if strong else 1) * sc)))

    # --- sign dividers + names
    for i in range(12):
        lon = i * 30.0
        d.line([pt(r_in, lon), pt(r_out, lon)], fill=t["ring"], width=max(1, int(2 * sc)))
        mx, my = pt((r_out + r_in) / 2, lon + 15)
        col = t["gold"] if i in (0, 3, 6, 9) else t["ink"]
        d.text((mx, my), SIGNS[i], font=f_sign, fill=col, anchor="mm")

    # --- house cusps
    for n in range(1, 13):
        c = cusps[n - 1]
        nxt = cusps[n % 12]
        major = n in (1, 4, 7, 10)
        d.line([pt(r_core, c), pt(r_house, c)],
               fill=t["cusp_major"] if major else t["cusp_minor"],
               width=max(1, int((3 if major else 2) * sc)))
        span = (nxt - c) % 360
        mid = (c + span / 2) % 360
        hx, hy = pt(r_house - 38 * sc, mid)
        d.text((hx, hy), str(n), font=f_house, fill=t["house_no"], anchor="mm")

    # --- aspects inside the core
    if show_aspects:
        for a in chart.get("aspects", []):
            pa, pb = a["a"], a["b"]
            if pa not in chart["positions"] or pb not in chart["positions"]:
                continue
            if pa not in GLYPH and pa not in ("Ascendant", "MC"):
                continue
            if pb not in GLYPH and pb not in ("Ascendant", "MC"):
                continue
            col, wd = ASPECT_STYLE.get(a["aspect"], (t["dim"], 1))
            d.line([pt(r_core, chart["positions"][pa]["lon"]),
                    pt(r_core, chart["positions"][pb]["lon"])],
                   fill=col, width=max(1, int(wd * sc)))

    # --- planets, clustered so labels never overlap
    items = sorted(((b, chart["positions"][b]) for b in BODY_ORDER
                    if b in chart["positions"]), key=lambda x: scr(x[1]["lon"]))
    clusters, cur = [], [items[0]] if items else []
    for it in items[1:]:
        gap = abs((scr(it[1]["lon"]) - scr(cur[-1][1]["lon"]) + 180) % 360 - 180)
        if gap < 10:
            cur.append(it)
        else:
            clusters.append(cur)
            cur = [it]
    if cur:
        clusters.append(cur)

    rad = 27 * sc
    for cl in clusters:
        k = len(cl)
        for j, (body, p) in enumerate(cl):
            off = (j - (k - 1) / 2.0) * (10.0 * max(1.0, sc))
            x, y = pta(r_planet, scr(p["lon"]) + off)
            d.ellipse([x - rad, y - rad, x + rad, y + rad],
                      fill=t["planet_bg"], outline=t["gold"], width=max(1, int(2 * sc)))
            d.text((x, y), GLYPH.get(body, "?"), font=f_planet,
                   fill=t["gold"] if body in ("Sun", "Moon") else t["ink"], anchor="mm")
            txt = fmt_deg(p["lon"]) + (" R" if p.get("retro") else "")
            # degrees stack above/below the glyph, alternating inside a cluster
            dy = -46 * sc if (k > 1 and j % 2 == 0) else 46 * sc
            d.text((x, y + dy), txt, font=f_tiny, fill=t["deg"], anchor="mm")

    # --- soft backdrop so the centre caption stays legible over the aspect web
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(ov).ellipse(
        [cx - 190 * sc, cy - 80 * sc, cx + 190 * sc, cy + 80 * sc],
        fill=(11, 17, 32, 210))
    img = Image.alpha_composite(img.convert("RGBA"), ov).convert("RGB")
    d = ImageDraw.Draw(img)

    # --- four angles (after the backdrop, so the axis stays unbroken)
    for lon, label, horizontal in ((asc, "ASC 上升", False), (dsc, "DSC 下降", False),
                                   (mc, "MC 天顶", True), (ic, "IC 天底", True)):
        x0, y0 = pt(0, lon)
        x1, y1 = pt(r_in, lon)
        d.line([(x0, y0), (x1, y1)], fill=t["gold"], width=max(1, int(3 * sc)))
        # put the label beside the axis, never on top of it
        dx, dy = x1 - x0, y1 - y0
        norm = math.hypot(dx, dy) or 1.0
        px, py = -dy / norm, dx / norm
        if horizontal:
            if px < 0:
                px, py = -px, -py      # MC / IC: nudge to the right
        elif py < 0:
            px, py = -px, -py          # ASC / DSC: nudge downward
        tx, ty = pt(r_in - 27 * sc, lon)
        d.text((tx + px * 48 * sc, ty + py * 48 * sc), label,
               font=f_small, fill=t["gold"], anchor="mm")

    # --- centre caption
    inp = chart["input"]
    d.text((cx, cy - 24 * sc), f'{inp["date"]}  {inp["time"]}  UTC{inp["utc_offset"]:+g}',
           font=f_house, fill=t["gold"], anchor="mm")
    d.text((cx, cy + 14 * sc),
           f'{inp["lat"]:+.2f} / {inp["lon"]:+.2f}', font=f_small, fill=t["dim"], anchor="mm")
    d.text((cx, cy + 46 * sc),
           f'ASC {sign_label(asc)} {fmt_deg(asc)}', font=f_small, fill=t["dim"], anchor="mm")

    # --- legend
    for i, (label, key) in enumerate(ASPECT_LEGEND):
        col, wd = ASPECT_STYLE[key]
        yy = 44 * sc + i * 34 * sc
        d.line([44 * sc, yy, 84 * sc, yy], fill=col, width=max(1, int(4 * sc)))
        d.text((94 * sc, yy), label, font=f_small, fill=t["dim"], anchor="lm")

    # --- footer
    d.text((44 * sc, H - 100 * sc), "宫位制 / houses: Porphyry", font=f_small,
           fill=t["dim"], anchor="lm")
    d.text((44 * sc, H - 68 * sc), f"天顶 / MC: {sign_label(mc)} {fmt_deg(mc)}",
           font=f_small, fill=t["dim"], anchor="lm")
    d.text((44 * sc, H - 36 * sc),
           "precision: Sun ~0.01° · Moon ~0.3° · planets ~0.1-1° · ASC ±1° per 4 min",
           font=f_tiny, fill=t["dim"], anchor="lm")

    img.save(out_path)
    return clusters


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Render a natal chart wheel from chart.py --json output.",
        epilog="Entertainment only. Not prediction, not advice.")
    p.add_argument("json", help="chart JSON produced by chart.py --json")
    p.add_argument("out", nargs="?", default="chart.png", help="output PNG (default chart.png)")
    p.add_argument("--size", type=int, default=1500, help="square pixel size (default 1500)")
    p.add_argument("--no-aspects", action="store_true", help="skip the aspect web")
    args = p.parse_args(argv)

    try:
        # utf-8-sig: tolerate a BOM, which Windows editors like to add
        with open(args.json, encoding="utf-8-sig") as fh:
            chart = json.load(fh)
    except OSError as exc:
        sys.stderr.write(f"cannot read {args.json}: {exc.strerror or exc}\n"
                         "run chart.py ... --json chart.json first\n")
        return 1
    except json.JSONDecodeError as exc:
        sys.stderr.write(f"{args.json} is not valid JSON: {exc}\n")
        return 1
    for key in ("positions", "cusps", "input"):
        if key not in chart:
            sys.stderr.write(f"{args.json} is missing '{key}' — is it a chart.py output?\n")
            return 1

    clusters = render(chart, args.out, size=args.size, show_aspects=not args.no_aspects)
    print(f"wrote {args.out} ({args.size}x{args.size})")
    if clusters:
        print("clusters:", "  ".join("".join(GLYPH.get(b, "?") for b, _ in cl)
                                      for cl in clusters))
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
