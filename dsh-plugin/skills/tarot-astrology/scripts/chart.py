#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
chart.py — birth chart (natal chart) calculator.

Stdlib only, makes no network calls, no third-party packages. Python 3.8+.
Geocentric tropical positions, Porphyry houses, major aspects.

    python chart.py --date 2000-06-15 --time 09:15 --utc-offset 0 \
                    --lat 51.51 --lon -0.13

    python chart.py --date 2000-06-15 --time 09:15 --utc-offset 8 \
                    --city shanghai --json chart.json

Accuracy (measured against VSOP87 / ELP-MPP02, not claimed)
  backend   how it computes              typical error
  swisseph  Swiss Ephemeris              milliarcsecond   pip install pyswisseph
  pymeeus   VSOP87 + ELP-MPP02           ~1 arcsecond     pip install pymeeus
  builtin   truncated series, no install
              Sun              0.005 deg
              Moon             0.03 deg
              Mercury..Neptune 0.02-0.16 deg  (Saturn is the worst)
              Pluto            0.1-0.7 deg      (approximate elements drift
                                                 away from J2000)

  Ascendant / MC   depends entirely on the birth time. Four minutes of clock
                   time moves the Ascendant about one degree. An unknown time
                   means an unknown Ascendant: say so instead of guessing.
  Houses           Porphyry (quadrant trisection). Placidus/Koch differ.

chart.py uses whichever backend imports, so a plain Python gets builtin and a
Python with pymeeus installed gets arcseconds. Nothing is ever downloaded at
runtime — all three compute, none fetch data.

Entertainment only. Not prediction, not advice.
"""

import argparse
import json
import math
import os
import sys
from datetime import datetime, timedelta, timezone

R = math.pi / 180.0

# Optional dependencies installed by install-deps.* into <repo>/.deps, for cases
# where the system Python will not accept a normal install.
_LOCAL_DEPS = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".deps")
if os.path.isdir(_LOCAL_DEPS) and _LOCAL_DEPS not in sys.path:
    sys.path.insert(0, _LOCAL_DEPS)

SIGNS = [
    ("白羊", "Aries"), ("金牛", "Taurus"), ("双子", "Gemini"), ("巨蟹", "Cancer"),
    ("狮子", "Leo"), ("处女", "Virgo"), ("天秤", "Libra"), ("天蝎", "Scorpio"),
    ("射手", "Sagittarius"), ("摩羯", "Capricorn"), ("水瓶", "Aquarius"), ("双鱼", "Pisces"),
]

# Approximate city coordinates (deg). Convenience only: pass --lat/--lon for anything serious.
CITIES = {
    "beijing": (39.90, 116.41), "shanghai": (31.23, 121.47), "guangzhou": (23.13, 113.26),
    "shenzhen": (22.54, 114.06), "chengdu": (30.57, 104.07), "chongqing": (29.56, 106.55),
    "hangzhou": (30.27, 120.16), "nanjing": (32.06, 118.80), "wuhan": (30.59, 114.31),
    "xian": (34.34, 108.94), "tianjin": (39.13, 117.20), "suzhou": (31.30, 120.62),
    "qingdao": (36.07, 120.38), "changsha": (28.23, 112.94), "zhengzhou": (34.75, 113.63),
    "shenyang": (41.81, 123.43), "harbin": (45.80, 126.53), "kunming": (25.04, 102.72),
    "xiamen": (24.48, 118.09), "fuzhou": (26.07, 119.30), "hefei": (31.82, 117.23),
    "jinan": (36.65, 117.12), "dalian": (38.91, 121.61), "ningbo": (29.87, 121.55),
    "nanchang": (28.68, 115.86), "haikou": (20.04, 110.32), "taiyuan": (37.87, 112.55),
    "shijiazhuang": (38.04, 114.51), "hohhot": (40.84, 111.75), "lanzhou": (36.06, 103.83),
    "urumqi": (43.83, 87.62), "guiyang": (26.65, 106.63), "nanning": (22.82, 108.37),
    "hongkong": (22.32, 114.17), "taipei": (25.03, 121.57), "macau": (22.20, 113.54),
    "tokyo": (35.68, 139.69), "osaka": (34.69, 135.50), "seoul": (37.57, 126.98),
    "singapore": (1.35, 103.82), "bangkok": (13.76, 100.50), "kualalumpur": (3.14, 101.69),
    "jakarta": (-6.21, 106.85), "mumbai": (19.08, 72.88), "delhi": (28.61, 77.21),
    "dubai": (25.20, 55.27), "istanbul": (41.01, 28.98), "cairo": (30.04, 31.24),
    "moscow": (55.76, 37.62), "london": (51.51, -0.13), "paris": (48.86, 2.35),
    "berlin": (52.52, 13.40), "rome": (41.90, 12.50), "madrid": (40.42, -3.70),
    "newyork": (40.71, -74.01), "losangeles": (34.05, -118.24), "sanfrancisco": (37.77, -122.42),
    "chicago": (41.88, -87.63), "toronto": (43.65, -79.38), "vancouver": (49.28, -123.12),
    "mexico": (19.43, -99.13), "saopaulo": (-23.55, -46.63),
    "sydney": (-33.87, 151.21), "melbourne": (-37.81, 144.96), "auckland": (-36.85, 174.76),
}

BODIES = ["Sun", "Moon", "Mercury", "Venus", "Mars", "Jupiter", "Saturn",
          "Uranus", "Neptune", "Pluto"]

ZH = {"Sun": "太阳", "Moon": "月亮", "Mercury": "水星", "Venus": "金星", "Mars": "火星",
      "Jupiter": "木星", "Saturn": "土星", "Uranus": "天王", "Neptune": "海王",
      "Pluto": "冥王", "Ascendant": "上升", "MC": "天顶"}


def norm360(x):
    return x % 360.0


def sign_of(lon):
    lon = norm360(lon)
    idx = int(lon // 30)
    deg = lon % 30
    return idx, deg


def fmt(lon, bilingual=True):
    idx, deg = sign_of(lon)
    zh, en = SIGNS[idx]
    d, m = int(deg), int(round((deg % 1) * 60))
    if m == 60:
        d, m = d + 1, 0
    label = f"{zh}{en}" if bilingual else zh
    return f"{label} {d:2d}°{m:02d}'"


def to_jd(dt_utc):
    """Julian Day from a naive datetime already expressed in UTC."""
    y, m = dt_utc.year, dt_utc.month
    d = dt_utc.day + (dt_utc.hour + dt_utc.minute / 60 + dt_utc.second / 3600) / 24.0
    if m <= 2:
        y -= 1
        m += 12
    a = y // 100
    b = 2 - a + a // 4
    return math.floor(365.25 * (y + 4716)) + math.floor(30.6001 * (m + 1)) + d + b - 1524.5


# ------------------------------------------------------------ ephemeris

def moon_lon(j):
    T = (j - 2451545.0) / 36525.0
    Lp = (218.3164477 + 481267.88123421 * T - 0.0015786 * T * T
          + T ** 3 / 538841.0 - T ** 4 / 65194000.0)
    D = (297.8501921 + 445267.1114034 * T - 0.0018819 * T * T
         + T ** 3 / 545868.0 - T ** 4 / 113065000.0)
    M = 357.5291092 + 35999.0502909 * T - 0.0001536 * T * T + T ** 3 / 24490000.0
    Mp = (134.9633964 + 477198.8675055 * T + 0.0087414 * T * T
          + T ** 3 / 69699.0 - T ** 4 / 14712000.0)
    F = (93.2720950 + 483202.0175233 * T - 0.0036539 * T * T
         - T ** 3 / 3526000.0 + T ** 4 / 863310000.0)
    lam = (Lp
           + 6.288774 * math.sin(Mp * R) + 1.274027 * math.sin((2 * D - Mp) * R)
           + 0.658314 * math.sin(2 * D * R) + 0.213618 * math.sin(2 * Mp * R)
           - 0.185116 * math.sin(M * R) - 0.114332 * math.sin(2 * F * R)
           + 0.058793 * math.sin((2 * D - 2 * Mp) * R)
           + 0.057066 * math.sin((2 * D - M - Mp) * R)
           + 0.053322 * math.sin((2 * D + Mp) * R)
           + 0.045758 * math.sin((2 * D - M) * R)
           - 0.040923 * math.sin((M - Mp) * R) - 0.034720 * math.sin(D * R)
           - 0.030383 * math.sin((M + Mp) * R)
           + 0.015327 * math.sin((2 * D - 2 * F) * R)
           - 0.012528 * math.sin((Mp + 2 * F) * R)
           + 0.010980 * math.sin((Mp - 2 * F) * R))
    return norm360(lam)


def sun_lon(j):
    T = (j - 2451545.0) / 36525.0
    L0 = 280.46646 + 36000.76983 * T
    M = 357.52911 + 35999.05029 * T
    C = ((1.914602 - 0.004817 * T) * math.sin(M * R)
         + (0.019993 - 0.000101 * T) * math.sin(2 * M * R)
         + 0.000289 * math.sin(3 * M * R))
    omega = 125.04 - 1934.136 * T
    return norm360(L0 + C - 0.00569 - 0.00478 * math.sin(omega * R))


# a, adot, e, edot, i, idot, L, Ldot, varpi, varpidot, node, nodedot
ELEM = {
    "Mercury": (0.38709927, 0.00000037, 0.20563593, 0.00001906, 7.00497902, -0.00594749,
                252.25032350, 149472.67411175, 77.45779628, 0.16047689, 48.33076593, -0.12534081),
    "Venus": (0.72333566, 0.00000390, 0.00677672, -0.00004107, 3.39467605, -0.00078890,
              181.97909950, 58517.81538729, 131.60246718, 0.00268329, 76.67984255, -0.27769418),
    "Earth": (1.00000261, 0.00000562, 0.01671123, -0.00004392, -0.00001531, -0.01294668,
              100.46457166, 35999.37244981, 102.93768193, 0.32327364, 0.0, 0.0),
    "Mars": (1.52371034, 0.00001847, 0.09339410, 0.00007882, 1.84969142, -0.00813131,
             -4.55343205, 19140.30268499, -23.94362959, 0.44441088, 49.55953891, -0.29257343),
    "Jupiter": (5.20288700, -0.00011607, 0.04838624, -0.00013253, 1.30439695, -0.00183714,
                34.39644051, 3034.74612775, 14.72847983, 0.21252668, 100.47390909, 0.20469106),
    "Saturn": (9.53667594, -0.00125060, 0.05386179, -0.00050991, 2.48599187, 0.00193609,
               49.95424423, 1222.49362201, 92.59887831, -0.41897216, 113.66242448, -0.28867794),
    "Uranus": (19.18916464, -0.00196176, 0.04725744, -0.00004397, 0.77263783, -0.00242939,
               313.23810451, 428.48202785, 170.95427630, 0.40805281, 74.01692503, 0.04240589),
    "Neptune": (30.06992276, 0.00026291, 0.00859048, 0.00005105, 1.77004347, 0.00035372,
                -55.12002969, 218.45945325, 44.96476227, -0.32241464, 131.78422574, -0.00508664),
    "Pluto": (39.48211675, -0.00031596, 0.24882730, 0.00005170, 17.14001206, 0.00004818,
              238.92903833, 145.20780515, 224.06891629, -0.04062942, 110.30393684, -0.01183482),
}


def helio(name, j):
    T = (j - 2451545.0) / 36525.0
    a0, ad, e0, ed, i0, idd, l0, ld, w0, wd, n0, nd = ELEM[name]
    a = a0 + ad * T
    e = e0 + ed * T
    inc = (i0 + idd * T) * R
    big_l = l0 + ld * T
    varpi = w0 + wd * T
    node = (n0 + nd * T) * R
    peri = (varpi - (n0 + nd * T)) * R
    m = norm360(big_l - varpi)
    if m > 180:
        m -= 360
    m *= R
    ea = m + e * math.sin(m)
    for _ in range(50):
        d_ea = (ea - e * math.sin(ea) - m) / (1 - e * math.cos(ea))
        ea -= d_ea
        if abs(d_ea) < 1e-12:
            break
    xh = a * (math.cos(ea) - e)
    yh = a * math.sqrt(1 - e * e) * math.sin(ea)
    cw, sw = math.cos(peri), math.sin(peri)
    cn, sn = math.cos(node), math.sin(node)
    ci, si = math.cos(inc), math.sin(inc)
    x = (cw * cn - sw * sn * ci) * xh + (-sw * cn - cw * sn * ci) * yh
    y = (cw * sn + sw * cn * ci) * xh + (-sw * sn + cw * cn * ci) * yh
    z = (sw * si) * xh + (cw * si) * yh
    return x, y, z


def geo_lon(name, j):
    px, py, _ = helio(name, j)
    ex, ey, _ = helio("Earth", j)
    lon_j2000 = math.degrees(math.atan2(py - ey, px - ex))
    return precess_from_j2000(lon_j2000, (j - 2451545.0) / 36525.0)


# ------------------------------------------------------------ time scales

def delta_t(jd_ut):
    """TT - UT, in seconds (Espenak & Meeus). Good to about a second, 1900-2100."""
    y = 2000.0 + (jd_ut - 2451545.0) / 365.25
    if y < 1900.0 or y > 2150.0:
        return 0.0
    if y < 1920.0:
        t = y - 1900.0
        return -2.79 + 1.494119 * t - 0.0598939 * t ** 2 + 0.0061966 * t ** 3 - 0.000197 * t ** 4
    if y < 1941.0:
        t = y - 1920.0
        return 21.20 + 0.84493 * t - 0.076100 * t ** 2 + 0.0020936 * t ** 3
    if y < 1961.0:
        t = y - 1950.0
        return 29.07 + 0.407 * t - t ** 2 / 233.0 + t ** 3 / 2547.0
    if y < 1986.0:
        t = y - 1975.0
        return 45.45 + 1.067 * t - t ** 2 / 260.0 - t ** 3 / 718.0
    if y < 2005.0:
        t = y - 2000.0
        return (63.86 + 0.3345 * t - 0.060374 * t ** 2 + 0.0017275 * t ** 3
                + 0.000651814 * t ** 4 + 0.00002373599 * t ** 5)
    if y < 2050.0:
        t = y - 2000.0
        return 62.92 + 0.32217 * t + 0.005589 * t ** 2
    u = (y - 1820.0) / 100.0
    return -20.0 + 32.0 * u * u - 0.5628 * (2150.0 - y)


def jd_tt(jd_ut):
    """Terrestrial Time JD, for the position series."""
    return jd_ut + delta_t(jd_ut) / 86400.0


def precess_from_j2000(lon_deg, T):
    """J2000 mean-ecliptic longitude -> mean equinox of date (general precession)."""
    arcsec = 5029.0966 * T + 1.11113 * T * T - 0.000006 * T * T * T
    return norm360(lon_deg + arcsec / 3600.0)


# ------------------------------------------------------------ ephemeris backends
#
# Three ways to get the same ten longitudes. The best one that imports wins:
#
#   swisseph   Swiss Ephemeris       milliarcsecond     pip install pyswisseph
#   pymeeus    VSOP87 + ELP-MPP02    ~1 arcsecond       pip install pymeeus
#   builtin    truncated series      0.01-0.15 degree   nothing to install
#
# --precision names a backend, or keeps auto. Nothing here ever downloads data
# at runtime: all three compute, none fetch.

_BACKEND = "builtin"

_SWE_IDS = {"Sun": 0, "Moon": 1, "Mercury": 2, "Venus": 3, "Mars": 4,
            "Jupiter": 5, "Saturn": 6, "Uranus": 7, "Neptune": 8, "Pluto": 9}

_PLANET_MODS = {}

PRECISION_NOTE = {
    "swisseph": "Swiss Ephemeris, milliarcsecond",
    "pymeeus": "VSOP87 / ELP-MPP02, ~1 arcsecond",
    "builtin": "truncated series: Sun 0.005 deg, Moon 0.03, planets <=0.16, Pluto <=0.7",
}


def available_backends():
    have = []
    try:
        import swisseph  # noqa: F401
        have.append("swisseph")
    except Exception:
        pass
    try:
        import pymeeus  # noqa: F401
        have.append("pymeeus")
    except Exception:
        pass
    have.append("builtin")
    return have


def choose_backend(requested="auto"):
    """Pick an ephemeris backend. 'auto' takes the most precise one installed."""
    global _BACKEND
    have = available_backends()
    if requested in (None, "auto"):
        _BACKEND = have[0]
    elif requested in have:
        _BACKEND = requested
    else:
        sys.stderr.write(
            f"{requested} is not importable here (found: {', '.join(have)}); "
            f"falling back to {have[0]}.\n")
        _BACKEND = have[0]
    return _BACKEND


def _swe_positions(jd_ut):
    """{name: (lon, speed)} from Swiss Ephemeris. calc_ut wants UT, not TT."""
    import swisseph as swe
    out = {}
    for name, pid in _SWE_IDS.items():
        vals = None
        for flag in (getattr(swe, "FLG_SWIEPH", 2), getattr(swe, "FLG_MOSEPH", 4)):
            try:
                res = swe.calc_ut(jd_ut, pid, flag | getattr(swe, "FLG_SPEED", 256))
            except Exception:
                continue
            vals = res[0] if isinstance(res[0], (tuple, list)) else res
            if vals:
                break
        out[name] = (norm360(vals[0]), vals[3] if len(vals) > 3 else None)
    return out


def _pymeeus_mods():
    if not _PLANET_MODS:
        from pymeeus.Mercury import Mercury
        from pymeeus.Venus import Venus
        from pymeeus.Mars import Mars
        from pymeeus.Jupiter import Jupiter
        from pymeeus.Saturn import Saturn
        from pymeeus.Uranus import Uranus
        from pymeeus.Neptune import Neptune
        from pymeeus.Pluto import Pluto
        _PLANET_MODS.update({"Mercury": Mercury, "Venus": Venus, "Mars": Mars,
                             "Jupiter": Jupiter, "Saturn": Saturn, "Uranus": Uranus,
                             "Neptune": Neptune, "Pluto": Pluto})
    return _PLANET_MODS


def _first_floats(res):
    """pymeeus returns tuples of Angle/float in varying lengths: flatten to floats."""
    out = []

    def walk(x):
        if isinstance(x, (tuple, list)):
            for item in x:
                walk(item)
        else:
            try:
                out.append(float(x))
            except (TypeError, ValueError):
                pass

    walk(res)
    return out


def _pymeeus_positions(jd_ut):
    """{name: (lon, speed)} from VSOP87 (planets), ELP-MPP02 (Moon), Meeus (Sun).

    Planets need three corrections on top of the raw VSOP87 geometry:
    light-time (planet at t - tau), nutation in longitude, annual aberration.
    """
    from pymeeus.Epoch import Epoch
    from pymeeus.Earth import Earth
    from pymeeus.Sun import Sun
    from pymeeus.Moon import Moon
    from pymeeus import Coordinates

    jd = jd_tt(jd_ut)
    ep = Epoch(jd)
    out = {}

    out["Sun"] = (norm360(_first_floats(Sun.apparent_geocentric_position(ep))[0]), None)

    moon = _first_floats(Moon.apparent_ecliptical_pos(ep))
    out["Moon"] = (norm360(moon[0]), None)

    try:
        dpsi = float(Coordinates.nutation_longitude(ep))   # arcseconds
        if abs(dpsi) < 0.01:      # some versions hand back degrees
            dpsi *= 3600.0
    except Exception:
        dpsi = 0.0

    sun_lon = out["Sun"][0]
    l0, b0, r0 = Earth.geometric_heliocentric_position(ep)
    l0, b0, r0 = float(l0), float(b0), float(r0)
    ex = r0 * math.cos(b0 * R) * math.cos(l0 * R)
    ey = r0 * math.cos(b0 * R) * math.sin(l0 * R)
    ez = r0 * math.sin(b0 * R)

    for name, mod in _pymeeus_mods().items():
        tau, dist = 0.0, 1.0
        for _ in range(3):
            l, b, r = mod.geometric_heliocentric_position(Epoch(jd - tau))
            l, b, r = float(l), float(b), float(r)
            px = r * math.cos(b * R) * math.cos(l * R)
            py = r * math.cos(b * R) * math.sin(l * R)
            pz = r * math.sin(b * R)
            gx, gy, gz = px - ex, py - ey, pz - ez
            dist = math.sqrt(gx * gx + gy * gy + gz * gz)
            tau = dist / 173.1446328          # AU/day, one light-time iteration
            lon = norm360(math.degrees(math.atan2(gy, gx)))
            lat = math.degrees(math.atan2(gz, math.hypot(gx, gy)))
        # apparent place: nutation + annual aberration
        lon += dpsi / 3600.0
        if abs(math.cos(lat * R)) > 1e-6:
            lon += (-20.49552 * math.cos((sun_lon - lon) * R)
                    / math.cos(lat * R)) / 3600.0
        out[name] = (norm360(lon), None)
    return out


def _compute_positions(jd_ut):
    if _BACKEND == "swisseph":
        return _swe_positions(jd_ut)
    if _BACKEND == "pymeeus":
        return _pymeeus_positions(jd_ut)
    return {b: (body_lon_builtin(b, jd_tt(jd_ut)), None) for b in BODIES}


def body_lon_builtin(name, j_tt):
    if name == "Sun":
        return sun_lon(j_tt)
    if name == "Moon":
        return moon_lon(j_tt)
    return geo_lon(name, j_tt)


_POS_CACHE = {"key": None, "data": None}


def positions_at(jd_ut):
    key = (round(jd_ut, 7), _BACKEND)
    if _POS_CACHE["key"] != key:
        _POS_CACHE["data"] = _compute_positions(jd_ut)
        _POS_CACHE["key"] = key
    return _POS_CACHE["data"]


def body_lon(name, j):
    return positions_at(j)[name][0]


def is_retro(name, j):
    speed = positions_at(j)[name][1]
    if speed is not None:
        return speed < 0
    if name in ("Sun", "Moon"):
        return False
    a = body_lon(name, j)
    b = body_lon(name, j + 0.5)
    return ((b - a + 180) % 360 - 180) < 0


# ------------------------------------------------------------ angles & houses

def ramc_deg(j, lon_east):
    T = (j - 2451545.0) / 36525.0
    gmst = (280.46061837 + 360.98564736629 * (j - 2451545.0)
            + 0.000387933 * T * T - T ** 3 / 38710000.0)
    return norm360(gmst + lon_east)


def asc_mc(j, lon_east, lat):
    T = (j - 2451545.0) / 36525.0
    ramc = ramc_deg(j, lon_east) * R
    eps = (23.439291 - 0.0130042 * T) * R
    asc = math.atan2(math.cos(ramc),
                     -(math.sin(ramc) * math.cos(eps) + math.tan(lat * R) * math.sin(eps)))
    mc = math.atan2(math.sin(ramc), math.cos(ramc) * math.cos(eps))
    return norm360(math.degrees(asc)), norm360(math.degrees(mc))


def porphyry(asc, mc):
    """Twelve cusps, quadrant trisection."""
    armc = mc
    q1 = norm360(asc - armc)          # MC -> ASC
    ic = norm360(mc + 180)
    q2 = norm360(ic - asc)            # ASC -> IC
    c11 = norm360(mc + q1 / 3)
    c12 = norm360(mc + 2 * q1 / 3)
    c2 = norm360(asc + q2 / 3)
    c3 = norm360(asc + 2 * q2 / 3)
    return [asc, c2, c3, ic, norm360(c11 + 180), norm360(c12 + 180),
            norm360(asc + 180), norm360(c2 + 180), norm360(c3 + 180), mc, c11, c12]


def house_of(lon, cusps):
    for h in range(12):
        start = cusps[h]
        end = cusps[(h + 1) % 12]
        span = norm360(end - start)
        if span == 0:
            continue
        if norm360(lon - start) < span:
            return h + 1
    return 12


# ------------------------------------------------------------ aspects

ASPECTS = [
    (0, "conjunction", "合"), (60, "sextile", "六合"), (90, "square", "刑"),
    (120, "trine", "三合"), (180, "opposition", "冲"),
]


# Two orb conventions. "weights" is the modern form of the classical half-orb
# table (al-Biruni: Sun 15, Moon 12, Mercury/Venus 7, Mars 8, Jupiter/Saturn 9;
# Lilly 1647 widens the luminaries to 17 and 12.5) rounded to the values most
# software ships. "types" is the other mainstream school: give each aspect a
# single number and widen it for the luminaries. Neither is canon; the point is
# that a chart records which one was used.
ORB_MODES = ("weights", "types")
DEFAULT_ORBS = "weights"

_ORB_WEIGHT = {
    "Sun": 10, "Moon": 10,
    "Mercury": 7, "Venus": 7, "Mars": 7,
    "Jupiter": 5, "Saturn": 5, "Uranus": 5, "Neptune": 5, "Pluto": 5,
    "Ascendant": 6, "MC": 6,
}
_ORB_TYPE = {"conjunction": 8, "opposition": 8, "trine": 7,
             "square": 7, "sextile": 6}
_LUMINARIES = ("Sun", "Moon")
_ANGLES = ("Ascendant", "MC")

ORB_NOTE = {
    "weights": "per-body radius: Sun/Moon 10, Mercury/Venus/Mars 7, outer planets 5, "
               "angles 6; the wider of the two bodies applies",
    "types": "per-aspect: conjunction/opposition 8, trine/square 7, sextile 6, "
             "+2 when a luminary is involved, angles capped at 6",
}


def orb_for(na, nb, aspect_en, mode=DEFAULT_ORBS):
    """Allowed distance between the real angle and the exact aspect, in degrees.

    weights: each body carries a radius; the wider one wins, the way two
             classical moieties add up.
    types:   the aspect decides, +2 for a luminary, angles capped at 6.
    """
    if mode == "types":
        orb = _ORB_TYPE[aspect_en]
        if na in _LUMINARIES or nb in _LUMINARIES:
            orb += 2
        if na in _ANGLES or nb in _ANGLES:
            orb = min(orb, 6)
        return orb
    return max(_ORB_WEIGHT[na], _ORB_WEIGHT[nb])


def aspects(points, mode=DEFAULT_ORBS):
    """points: list of (key, lon). Every pair is compared against each aspect
    angle; the first one inside its orb wins, so 0 beats 60 beats 90."""
    if mode not in ORB_MODES:
        raise ValueError(f"unknown orb mode {mode!r}")
    out = []
    n = len(points)
    for i in range(n):
        for k in range(i + 1, n):
            (na, la), (nb, lb) = points[i], points[k]
            diff = abs(((la - lb + 180) % 360) - 180)
            for angle, en, zh in ASPECTS:
                d = abs(diff - angle)
                if d <= orb_for(na, nb, en, mode):
                    out.append({"a": na, "b": nb, "aspect": en, "zh": zh,
                                "angle": angle, "orb": round(d, 2),
                                "exact": round(angle, 1)})
                    break
    return sorted(out, key=lambda x: x["orb"])


# Chinese names people actually type, mapped onto the keys above.
CITY_ALIASES = {
    "北京": "beijing", "上海": "shanghai", "广州": "guangzhou", "深圳": "shenzhen",
    "杭州": "hangzhou", "南京": "nanjing", "苏州": "suzhou", "天津": "tianjin",
    "重庆": "chongqing", "成都": "chengdu", "武汉": "wuhan", "西安": "xian",
    "长沙": "changsha", "郑州": "zhengzhou", "青岛": "qingdao", "大连": "dalian",
    "沈阳": "shenyang", "哈尔滨": "harbin", "福州": "fuzhou", "贵阳": "guiyang",
    "海口": "haikou", "合肥": "hefei", "呼和浩特": "hohhot", "香港": "hongkong",
    "济南": "jinan", "昆明": "kunming", "兰州": "lanzhou", "澳门": "macau",
    "南昌": "nanchang", "南宁": "nanning", "宁波": "ningbo", "石家庄": "shijiazhuang",
    "太原": "taiyuan", "乌鲁木齐": "urumqi", "厦门": "xiamen", "台北": "taipei",
    "伦敦": "london", "纽约": "newyork", "洛杉矶": "losangeles",
    "旧金山": "sanfrancisco", "芝加哥": "chicago", "多伦多": "toronto",
    "温哥华": "vancouver", "墨西哥城": "mexico", "圣保罗": "saopaulo",
    "巴黎": "paris", "柏林": "berlin", "马德里": "madrid", "罗马": "rome",
    "莫斯科": "moscow", "伊斯坦布尔": "istanbul", "开罗": "cairo", "德里": "delhi",
    "孟买": "mumbai", "迪拜": "dubai", "曼谷": "bangkok", "新加坡": "singapore",
    "雅加达": "jakarta", "吉隆坡": "kualalumpur", "首尔": "seoul", "东京": "tokyo",
    "大阪": "osaka", "悉尼": "sydney", "墨尔本": "melbourne", "奥克兰": "auckland",
}


# ------------------------------------------------------------ main

def build_natal(date_s, time_s, utc_offset, lat, lon, orbs=DEFAULT_ORBS):
    try:
        birth = datetime.strptime(f"{date_s} {time_s}", "%Y-%m-%d %H:%M")
    except (ValueError, TypeError):
        sys.stderr.write(f"not a real date/time: '{date_s} {time_s}'. "
                         "Expected YYYY-MM-DD and HH:MM, e.g. 2000-06-15 09:15.\n")
        raise SystemExit(2)
    utc = birth - timedelta(hours=utc_offset)
    j = to_jd(utc)

    pos = {}
    for b in BODIES:
        lo = body_lon(b, j)
        pos[b] = {"lon": round(lo, 4), "sign": SIGNS[sign_of(lo)[0]][0],
                  "label": fmt(lo), "retro": is_retro(b, j)}

    asc, mc = asc_mc(j, lon, lat)
    pos["Ascendant"] = {"lon": round(asc, 4), "sign": SIGNS[sign_of(asc)[0]][0],
                        "label": fmt(asc), "retro": False}
    pos["MC"] = {"lon": round(mc, 4), "sign": SIGNS[sign_of(mc)[0]][0],
                 "label": fmt(mc), "retro": False}

    cusps = porphyry(asc, mc)
    for b in BODIES:
        pos[b]["house"] = house_of(pos[b]["lon"], cusps)
    pos["Ascendant"]["house"] = 1
    pos["MC"]["house"] = 10

    pts = [(b, pos[b]["lon"]) for b in BODIES] + [("Ascendant", asc), ("MC", mc)]
    asp = aspects(pts, orbs)

    return {
        "input": {"date": date_s, "time": time_s, "utc_offset": utc_offset,
                  "lat": lat, "lon": lon, "julian_day_ut": round(j, 6)},
        "ephemeris": {"backend": _BACKEND, "note": PRECISION_NOTE[_BACKEND],
                      "delta_t_seconds": round(delta_t(j), 2)},
        "orbs": {"mode": orbs, "note": ORB_NOTE[orbs]},
        "positions": pos,
        "cusps": [round(c, 4) for c in cusps],
        "aspects": asp,
    }


def render(chart):
    inp = chart["input"]
    lines = []
    lines.append(f"birth  {inp['date']} {inp['time']} UTC{inp['utc_offset']:+g}  "
                 f"({inp['lat']:+.2f}, {inp['lon']:+.2f})   JD {inp['julian_day_ut']}")
    lines.append("")
    lines.append("body        position                 house  R")
    lines.append("-" * 52)
    for b in BODIES:
        p = chart["positions"][b]
        lines.append(f"{ZH.get(b, b):<4} {b:<10} {p['label']:<22} {p['house']:>2}    "
                     f"{'R' if p['retro'] else ''}")
    for b in ("Ascendant", "MC"):
        p = chart["positions"][b]
        lines.append(f"{ZH[b]:<4} {b:<10} {p['label']:<22} {p['house']:>2}")

    lines.append("")
    lines.append("house cusps (Porphyry)")
    for i, c in enumerate(chart["cusps"]):
        lines.append(f"  {i + 1:>2}  {fmt(c)}")

    lines.append("")
    lines.append("aspects (tightest first)")
    if not chart["aspects"]:
        lines.append("  (none within orb)")
    for a in chart["aspects"]:
        lines.append(f"  {ZH.get(a['a'], a['a']):<4}-{a['zh']}-{ZH.get(a['b'], a['b']):<4} "
                     f"{a['orb']:>4.2f}°   ({a['a']} {a['aspect']} {a['b']})")

    lines.append("")
    eph = chart.get("ephemeris", {})
    lines.append(f"ephemeris: {eph.get('backend', 'builtin')} — {eph.get('note', '')}"
                 f"   dT {eph.get('delta_t_seconds', 0):+.1f}s")
    orb = chart.get("orbs", {})
    lines.append(f"orbs: {orb.get('mode', DEFAULT_ORBS)} — "
                 f"{len(chart['aspects'])} aspects — {orb.get('note', '')}")
    lines.append("angles: Asc/MC follow the birth time exactly; 4 minutes ~ 1 degree.")
    return "\n".join(lines)


def selftest():
    """Checks that hold without any network or ephemeris file."""
    choose_backend("auto")
    ok = True
    print(f"backend .............. {_BACKEND}")

    j_equinox = to_jd(datetime(2000, 3, 20, 7, 35))
    sun = body_lon("Sun", j_equinox)
    off = ((sun + 180) % 360) - 180
    line = f"2000 equinox Sun ..... {off:+.4f} deg (expect 0.00 +-0.02)"
    ok &= abs(off) < 0.02
    print(line + ("  ok" if abs(off) < 0.02 else "  FAIL"))

    dt2000 = delta_t(j_equinox)
    good_dt = abs(dt2000 - 63.9) < 1.5
    ok &= good_dt
    print(f"delta T 2000 ......... {dt2000:+.2f} s (expect 63.9 +-1.5)"
          + ("  ok" if good_dt else "  FAIL"))

    lons = [body_lon(b, j_equinox) for b in BODIES]
    in_range = all(0.0 <= v < 360.0 for v in lons)
    ok &= in_range
    print(f"longitudes in range .. {'ok' if in_range else 'FAIL'}")

    have = available_backends()[:-1]          # everything except builtin
    if have:
        ref_backend = have[0]
        choose_backend("builtin")
        base = {b: body_lon(b, j_equinox) for b in BODIES}
        choose_backend(ref_backend)
        worst, worst_body = 0.0, ""
        for b in BODIES:
            d = abs(((body_lon(b, j_equinox) - base[b] + 180) % 360) - 180)
            if d > worst:
                worst, worst_body = d, b
        ok &= worst < 1.0
        print(f"builtin vs {ref_backend:<10s} {worst * 60:5.1f}' worst ({worst_body})"
              + ("  ok" if worst < 1.0 else "  FAIL"))
        choose_backend("auto")

    print()
    print("RESULT: " + ("PASS" if ok else "FAIL"))
    return 0 if ok else 1


def main(argv=None):
    p = argparse.ArgumentParser(
        description="Birth chart calculator (geocentric, tropical, Porphyry houses).",
        epilog="Entertainment only. Not prediction, not advice.",
    )
    p.add_argument("--date", help="birth date, YYYY-MM-DD (local civil date)")
    p.add_argument("--time", help="birth time, HH:MM (local civil time)")
    p.add_argument("--utc-offset", type=float,
                   help="local offset from UTC in hours, e.g. 8 for UTC+8, -5 for UTC-5")
    p.add_argument("--lat", type=float, help="birth place latitude, +N")
    p.add_argument("--lon", type=float, help="birth place longitude, +E")
    p.add_argument("--city", help=f"or a bundled approximate city key ({len(CITIES)} available)")
    p.add_argument("--json", help="write the full chart to this JSON path")
    p.add_argument("--precision", default="auto",
                   choices=["auto", "swisseph", "pymeeus", "builtin"],
                   help="ephemeris backend; auto uses the most precise one installed")
    p.add_argument("--orbs", default=DEFAULT_ORBS, choices=list(ORB_MODES),
                   help="orb convention: weights (per body, default) or types "
                        "(per aspect); the chart records which one it used")
    p.add_argument("--list-cities", action="store_true", help="print bundled city keys and exit")
    p.add_argument("--selftest", action="store_true", help="run built-in checks and exit")
    args = p.parse_args(argv)

    if args.selftest:
        return selftest()

    if args.list_cities:
        print(" ".join(sorted(CITIES)))
        return 0

    if not (args.date and args.time) or args.utc_offset is None:
        sys.stderr.write("need --date, --time and --utc-offset "
                         "(or use --selftest / --list-cities).\n")
        return 1

    choose_backend(args.precision)

    lat, lon = args.lat, args.lon
    if args.city:
        raw = args.city.strip()
        key = raw.lower().replace(" ", "").replace("_", "")
        if key.endswith("市"):
            key = key[:-1]
        key = CITY_ALIASES.get(raw) or CITY_ALIASES.get(key) or key
        if key not in CITIES:
            sys.stderr.write(f"unknown city '{args.city}'. Use --list-cities "
                             f"(pinyin keys; Chinese names also work), or pass --lat/--lon.\n")
            return 1
        clat, clon = CITIES[key]
        lat = clat if lat is None else lat
        lon = clon if lon is None else lon
    if lat is None or lon is None:
        sys.stderr.write("need the birth place: pass --lat/--lon, or --city.\n")
        return 1

    chart = build_natal(args.date, args.time, args.utc_offset, lat, lon, args.orbs)
    print(render(chart))
    if args.json:
        with open(args.json, "w", encoding="utf-8") as fh:
            json.dump(chart, fh, ensure_ascii=False, indent=1)
        print(f"\nwrote {args.json}")
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
