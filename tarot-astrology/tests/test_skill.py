# -*- coding: utf-8 -*-
"""End-to-end tests for this skill.

Runs every documented command, checks the engines' invariants and the JSON
contract between chart.py and wheel.py, then checks the docs tell the truth.
Nothing outside this folder is touched; scratch files go to a temp directory.

    python tests/test_skill.py
"""
import json
import math
import os
import re
import subprocess
import sys
import pathlib
import tempfile

SKILL = pathlib.Path(__file__).resolve().parent.parent
def _scratch_dir():
    """A writable scratch folder. Some sandboxes hand out a TEMP that looks
    fine but refuses writes, so fall back to a folder next to this file."""
    forced = os.environ.get("TAROT_TEST_TMP")
    if forced:
        p = pathlib.Path(forced)
        p.mkdir(parents=True, exist_ok=True)
        return p
    p = pathlib.Path(tempfile.mkdtemp(prefix="tarot-astrology-test-"))
    probe = p / ".probe"
    try:
        probe.write_text("x", encoding="utf-8")
        probe.unlink()
    except OSError:
        p = pathlib.Path(__file__).resolve().parent / ".scratch"
        p.mkdir(parents=True, exist_ok=True)
    return p


TMP = _scratch_dir()
TAROT = SKILL / "scripts" / "tarot.py"
CHART = SKILL / "scripts" / "chart.py"
WHEEL = SKILL / "scripts" / "wheel.py"

TMP.mkdir(parents=True, exist_ok=True)
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1")
PY = sys.executable

rows = []


def check(name, ok, detail=""):
    rows.append((name, bool(ok), str(detail)[:200]))
    print(("  PASS  " if ok else "  FAIL  ") + name + ("" if ok else "\n         " + str(detail)[:200]))


def run(*args, cwd=None):
    return subprocess.run([PY, *[str(a) for a in args]], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", env=ENV, cwd=str(cwd or SKILL))


def section(title):
    print("\n== " + title + " ==")


# ---------------------------------------------------------------- tarot
section("tarot.py")

st = TMP / "t_state.json"
st.unlink(missing_ok=True)
r = run(TAROT, "--state", st, "new")
m = re.search(r"session (\S+)\s+digest ([0-9a-f]{16})\s+cards (\d+)\s+drawn (\d+)/(\d+)", r.stdout)
check("new: rc=0 and prints session/digest", r.returncode == 0 and m, r.stdout + r.stderr)
check("new: 78 cards, 0 drawn", m and int(m.group(3)) == 78 and int(m.group(4)) == 0, r.stdout)

r = run(TAROT, "--state", st, "fan")
check("fan: reports the same session", r.returncode == 0 and m and m.group(2) in r.stdout, r.stdout)
slots_listed = re.findall(r"(\d+)\[", r.stdout)
check("fan: lists all 78 slots face down",
      [int(s) for s in slots_listed] == list(range(1, 79)), slots_listed[:5])
check("fan: no card names leak before the draw",
      not any(n in r.stdout for n in ("愚者", "魔术师", "圣杯", "星币")), r.stdout)

r = run(TAROT, "--state", st, "draw", 3, 7, 42)
lines = [ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]
check("draw: three cards, in the order asked", r.returncode == 0 and len(lines) == 3
      and "slot  3" in lines[0] and "slot  7" in lines[1] and "slot 42" in lines[2], r.stdout)

r = run(TAROT, "--state", st, "fan")
taken_marks = set(re.findall(r"(\d+)\[x\]", r.stdout))
check("fan: three drawn slots are marked, the rest are not",
      taken_marks == {"3", "7", "42"} and r.stdout.count("[ ]") == 75, sorted(taken_marks))

r = run(TAROT, "--state", st, "draw", 3)
check("draw: a taken slot is refused", r.returncode != 0 and "already drawn" in (r.stdout + r.stderr),
      r.stdout + r.stderr)

for bad, why in ((79, "outside the fan"), (0, ""), (-3, "")):
    r = run(TAROT, "--state", st, "draw", bad)
    check(f"draw: slot {bad} refused", r.returncode != 0 and (why in (r.stdout + r.stderr) if why else r.returncode != 0),
          r.stdout + r.stderr)

r = run(TAROT, "--state", st, "draw", 90)
check("draw: 90 refused, no partial draw", r.returncode != 0 and "outside the fan" in (r.stdout + r.stderr), r.stdout + r.stderr)

r = run(TAROT, "--state", st, "last")
check("last: replays the previous three", r.returncode == 0 and len([ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]) == 3, r.stdout)

r = run(TAROT, "--state", st, "cards")
check("cards: 78 rows", r.returncode == 0 and len([ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]) == 78, r.stdout[:200])

# --expect: a short set must be refused without drawing anything, a long one
# is truncated to the spread size (see references/spreads.md, "一局怎么跑").
s = TMP / "expect.json"
s.unlink(missing_ok=True)
run(TAROT, "--state", s, "new")
r = run(TAROT, "--state", s, "draw", "7", "11", "--expect", "3")
check("draw --expect: short set refused", r.returncode == 2 and "Need 1 more" in r.stdout, r.stdout + r.stderr)
check("draw --expect: short set draws nothing",
      run(TAROT, "--state", s, "fan").stdout.count("[x]") == 0, "")
r = run(TAROT, "--state", s, "draw", "7", "11", "17", "24", "--expect", "3")
drawn = [ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]
check("draw --expect: long set truncated", r.returncode == 0 and len(drawn) == 3 and "dropping 1" in r.stdout,
      r.stdout + r.stderr)

# randomness and seed behaviour
digests = set()
for i in range(3):
    s = TMP / f"rand{i}.json"
    s.unlink(missing_ok=True)
    out = run(TAROT, "--state", s, "new").stdout
    digests.add(re.search(r"digest ([0-9a-f]{16})", out).group(1))
check("new: three sessions give three different shuffles", len(digests) == 3, digests)

s1, s2 = TMP / "seed1.json", TMP / "seed2.json"
s1.unlink(missing_ok=True); s2.unlink(missing_ok=True)
d1 = re.search(r"digest ([0-9a-f]{16})", run(TAROT, "--state", s1, "--seed", 42, "new").stdout).group(1)
d2 = re.search(r"digest ([0-9a-f]{16})", run(TAROT, "--state", s2, "--seed", 42, "new").stdout).group(1)
check("--seed reproduces the same shuffle (demo mode)", d1 == d2, f"{d1} vs {d2}")

# ritual presets
s_def = TMP / "ritual-default.json"
s_def.unlink(missing_ok=True)
out = run(TAROT, "--state", s_def, "new").stdout
st_def = json.loads(s_def.read_text(encoding="utf-8"))
check("new: default ritual is classic", st_def.get("ritual") == "classic" and "x7" in out, out.strip())
check("new: default keeps reversals in play",
      {c["ori"] for c in st_def["fan"]} == {"upright", "reversed"},
      sorted({c["ori"] for c in st_def["fan"]}))
check("new: default procedure recorded",
      "riffle x7" in st_def["procedure"] and "cut x3" in st_def["procedure"], st_def["procedure"])

s_up = TMP / "ritual-upright.json"
s_up.unlink(missing_ok=True)
run(TAROT, "--state", s_up, "new", "--ritual", "upright")
st_up = json.loads(s_up.read_text(encoding="utf-8"))
check("--ritual upright: every card lands upright",
      {c["ori"] for c in st_up["fan"]} == {"upright"}, sorted({c["ori"] for c in st_up["fan"]}))
check("--ritual upright: still 78 distinct cards",
      len({c["id"] for c in st_up["fan"]}) == 78 and len(st_up["fan"]) == 78, len(st_up["fan"]))

s_q = TMP / "ritual-quick.json"
s_q.unlink(missing_ok=True)
out_q = run(TAROT, "--state", s_q, "new", "--ritual", "quick").stdout
check("--ritual quick: shorter procedure and reversals kept",
      "x3" in out_q and {c["ori"] for c in json.loads(s_q.read_text(encoding="utf-8"))["fan"]}
      == {"upright", "reversed"}, out_q.strip())
check("--ritual bogus: rejected", run(TAROT, "--state", TMP / "ritual-bad.json", "new",
                                      "--ritual", "nope").returncode != 0)

# a full 12+1 spread, the real use case
s = TMP / "spread.json"
s.unlink(missing_ok=True)
run(TAROT, "--state", s, "new")
nums = [7, 11, 17, 8, 78, 71, 66, 56, 42, 31, 33, 77, 1]
r = run(TAROT, "--state", s, "draw", *nums)
lines = [ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]
names = [re.split(r"\s{2,}", ln.strip())[1] for ln in lines]
check("spread: thirteen slots accepted", r.returncode == 0 and len(lines) == 13, r.stdout[:300])
check("spread: thirteen different cards", len(set(names)) == 13, names)

# exhaustion
s = TMP / "all.json"
s.unlink(missing_ok=True)
run(TAROT, "--state", s, "new")
r = run(TAROT, "--state", s, "draw", *range(1, 79))
ok = r.returncode == 0 and len([ln for ln in r.stdout.splitlines() if re.match(r"\s*\d+\.", ln)]) == 78
check("draw: all 78 at once", ok, r.stdout[-300:])
r = run(TAROT, "--state", s, "draw", 1)
check("draw: refuses once the fan is empty", r.returncode != 0, r.stdout + r.stderr)

state = json.loads(st.read_text(encoding="utf-8"))
check("state: has session/procedure/digest/fan/drawn",
      all(k in state for k in ("session", "procedure", "digest", "fan", "drawn")), list(state))

r = run(TAROT, "--state", st, "selftest")
check("selftest: PASS", "PASS" in r.stdout and r.returncode == 0, r.stdout[-400:] + r.stderr[-200:])

# ---------------------------------------------------------------- chart
section("chart.py")

r = run(CHART, "--selftest")
check("selftest: PASS", "PASS" in r.stdout and r.returncode == 0, r.stdout[-600:] + r.stderr[-300:])

r = run(CHART)
check("no args: refuses with a usable message", r.returncode != 0 and "need --date" in (r.stdout + r.stderr),
      r.stdout + r.stderr)

r = run(CHART, "--date", "2000-06-15", "--lat", 51.51, "--lon", -0.13, "--utc-offset", 0)
check("missing --time: refused", r.returncode != 0, r.stdout + r.stderr)

r = run(CHART, "--date", "2000-13-45", "--time", "09:15", "--lat", 51.51, "--lon", -0.13, "--utc-offset", 0)
check("impossible date: refused, no traceback", r.returncode != 0 and "Traceback" not in (r.stdout + r.stderr),
      (r.stdout + r.stderr)[:300])

cj = TMP / "ref.json"
r = run(CHART, "--date", "2000-06-15", "--time", "09:15", "--lat", 51.51, "--lon", -0.13,
        "--utc-offset", 0, "--json", cj)
check("reference chart: rc=0 and json written", r.returncode == 0 and cj.exists(), r.stdout[-300:] + r.stderr[-300:])

d = json.loads(cj.read_text(encoding="utf-8-sig"))
check("json: top-level contract", set(d) >= {"input", "positions", "cusps", "aspects"}, list(d))
check("json: input echoes what was asked",
      d["input"]["date"] == "2000-06-15" and abs(d["input"]["utc_offset"]) < 1e-9, d["input"])
check("json: twelve bodies", len(d["positions"]) == 12, list(d["positions"]))
bad = [k for k, v in d["positions"].items()
       if not (isinstance(v.get("lon"), (int, float)) and 0 <= v["lon"] < 360
               and isinstance(v.get("house"), int) and 1 <= v["house"] <= 12
               and isinstance(v.get("retro"), bool) and v.get("label"))]
check("json: every body has lon/sign/label/retro/house", not bad, bad)

cusps = d["cusps"]
asc = d["positions"]["Ascendant"]["lon"]
check("json: twelve cusps", len(cusps) == 12, len(cusps))
steps = [(cusps[(i + 1) % 12] - cusps[i]) % 360 for i in range(12)]
check("json: cusps advance counter-clockwise, none empty",
      all(0 < s < 180 for s in steps), [round(s, 2) for s in steps])
check("json: cusp 1 == Ascendant", abs((cusps[0] - asc + 180) % 360 - 180) < 1e-6, (cusps[0], asc))

sun = d["positions"]["Sun"]["lon"]
check("reference: Sun at 84.57 deg (Gemini 24d34m)", abs(sun - 84.5722) < 0.06, sun)

allowed = {"conjunction": 0, "sextile": 60, "trine": 120, "square": 90, "opposition": 180}
check("json: orbs block names the convention", (d.get("orbs") or {}).get("mode") == "weights", d.get("orbs"))
WEIGHT = {"Sun": 10, "Moon": 10, "Mercury": 7, "Venus": 7, "Mars": 7,
          "Jupiter": 5, "Saturn": 5, "Uranus": 5, "Neptune": 5, "Pluto": 5,
          "Ascendant": 6, "MC": 6}
bad = [a for a in d["aspects"] if a["aspect"] not in allowed or abs(a["exact"] - allowed[a["aspect"]]) > 1e-9]
check("json: aspects use the five classic angles", not bad, bad[:3])
wide = [a for a in d["aspects"] if a["orb"] > max(WEIGHT[a["a"]], WEIGHT[a["b"]]) + 1e-9]
check("json: default mode is per-body, wider of the two wins", not wide, wide[:3])
orbs = [a["orb"] for a in d["aspects"]]
check("json: aspects sorted tightest first", orbs == sorted(orbs), orbs[:6])
check("json: ephemeris block present", isinstance(d.get("ephemeris"), dict)
      and d["ephemeris"].get("backend") in {"builtin", "pymeeus", "swisseph"}, d.get("ephemeris"))

# the other orb convention must behave like its description
ct = TMP / "ref_types.json"
rt = run(CHART, "--date", "2000-06-15", "--time", "09:15", "--lat", 51.51, "--lon", -0.13,
         "--utc-offset", 0, "--orbs", "types", "--json", ct)
check("--orbs types: rc=0 and json written", rt.returncode == 0 and ct.exists(),
      rt.stdout[-300:] + rt.stderr[-300:])
dt = json.loads(ct.read_text(encoding="utf-8-sig"))
check("--orbs types: convention echoed back", (dt.get("orbs") or {}).get("mode") == "types", dt.get("orbs"))
check("--orbs types: angle contacts stay within 6 deg",
      not [a for a in dt["aspects"] if {a["a"], a["b"]} & {"Ascendant", "MC"} and a["orb"] > 6 + 1e-9],
      [a for a in dt["aspects"] if {a["a"], a["b"]} & {"Ascendant", "MC"} and a["orb"] > 6 + 1e-9][:2])
check("--orbs types: no wider than its per-aspect numbers",
      not [a for a in dt["aspects"]
           if a["orb"] > {"conjunction": 10, "opposition": 10, "square": 9,
                          "trine": 9, "sextile": 8}[a["aspect"]] + 1e-9], dt["aspects"][:2])
wide_weights = {(a["a"], a["aspect"], a["b"]) for a in d["aspects"]}
wide_types = {(a["a"], a["aspect"], a["b"]) for a in dt["aspects"]}
check("--orbs: the two conventions disagree on at least one contact",
      wide_weights != wide_types, (len(wide_weights), len(wide_types)))
check("--orbs bogus: rejected with a clean message",
      run(CHART, "--date", "2000-06-15", "--time", "09:15", "--utc-offset", 0,
          "--lat", 51.51, "--lon", -0.13, "--orbs", "nope").returncode != 0)

# known sky, independent of this code
j = TMP / "j2000.json"
run(CHART, "--date", "2000-01-01", "--time", "12:00", "--lat", 0, "--lon", 0,
    "--utc-offset", 0, "--json", j, "--precision", "builtin")
s2000 = json.loads(j.read_text(encoding="utf-8-sig"))["positions"]["Sun"]["lon"]
check("accuracy: Sun at J2000 noon = 280.33 deg", abs(s2000 - 280.33) < 0.06, s2000)

e = TMP / "equinox.json"
run(CHART, "--date", "2000-03-20", "--time", "07:35", "--lat", 0, "--lon", 0,
    "--utc-offset", 0, "--json", e, "--precision", "builtin")
seq = json.loads(e.read_text(encoding="utf-8-sig"))["positions"]["Sun"]["lon"]
check("accuracy: Sun at the 2000 vernal equinox ~ 0 deg", min(seq, 360 - seq) < 0.10, seq)

r = run(CHART, "--date", "2026-11-30", "--time", "08:00", "--lat", -33.87, "--lon", 151.21, "--utc-offset", 11)
check("southern hemisphere: works", r.returncode == 0 and "上升" in r.stdout, (r.stdout + r.stderr)[-300:])

r = run(CHART, "--date", "2026-11-30", "--time", "08:00", "--lat", 51.51, "--lon", -0.13, "--utc-offset", 0)
check("negative longitude / zero offset: works", r.returncode == 0 and "上升" in r.stdout, (r.stdout + r.stderr)[-300:])

r = run(CHART, "--list-cities")
keys = r.stdout.split()
check("--list-cities: at least 60 keys", r.returncode == 0 and len(keys) >= 60, len(keys))
check("--list-cities: keys are pinyin", all(re.fullmatch(r"[a-z]+", k) for k in keys), keys[:5])

r = run(CHART, "--city", "北京", "--date", "2026-11-30", "--time", "08:00", "--utc-offset", 8)
check("--city: accepts a Chinese name", r.returncode == 0 and "上升" in r.stdout, (r.stdout + r.stderr)[-300:])

r = run(CHART, "--city", "上海市", "--date", "2026-11-30", "--time", "08:00", "--utc-offset", 8)
check("--city: tolerates the 市 suffix", r.returncode == 0 and "上升" in r.stdout, (r.stdout + r.stderr)[-200:])

r = run(CHART, "--city", "不存在的城市", "--date", "2026-11-30", "--time", "08:00", "--utc-offset", 8)
check("--city: unknown key refused, lists alternatives", r.returncode != 0 and "Traceback" not in (r.stdout + r.stderr),
      (r.stdout + r.stderr)[:200])

r = run(CHART, "--date", "2026-11-30", "--time", "08:00", "--lat", 31.2, "--lon", 121.5,
        "--utc-offset", 8, "--precision", "pymeeus")
check("--precision pymeeus: falls back cleanly when missing",
      r.returncode == 0 and ("pymeeus" in (r.stdout + r.stderr)), (r.stdout + r.stderr)[-300:])

r = run(CHART, "--date", "2026-11-30", "--time", "08:00", "--lat", 31.2, "--lon", 121.5,
        "--utc-offset", 8, "--precision", "builtin")
check("--precision builtin: works", r.returncode == 0 and "builtin" in r.stdout, r.stdout[-200:])

r = run(CHART, "--date", "2026-11-30", "--time", "25:99", "--lat", 31.2, "--lon", 121.5, "--utc-offset", 8)
check("impossible time: refused", r.returncode != 0 and "Traceback" not in (r.stdout + r.stderr), (r.stdout + r.stderr)[:200])

# ---------------------------------------------------------------- wheel
section("wheel.py")

out = TMP / "ref.png"
r = run(WHEEL, cj, out)
check("renders a chart.json", r.returncode == 0 and out.exists() and out.stat().st_size > 20000,
      f"{r.returncode} {r.stdout} {r.stderr}"[:300])
try:
    from PIL import Image

    def png_size(path):
        with Image.open(path) as im:   # close the handle, or Windows will not delete it
            return im.size

    check("png is 1500x1500 by default", png_size(out) == (1500, 1500), png_size(out))
    im900 = TMP / "ref900.png"
    run(WHEEL, cj, im900, "--size", 900)
    check("--size 900 honoured", png_size(im900) == (900, 900), png_size(im900))
    na = TMP / "refnoasp.png"
    r = run(WHEEL, cj, na, "--no-aspects", "--size", 600)
    check("--no-aspects still renders", r.returncode == 0 and png_size(na) == (600, 600), r.stdout + r.stderr)
except ImportError:
    check("pillow available", False, "Pillow not importable")

r = run(WHEEL, TMP / "nope.json", TMP / "nope.png")
check("missing input: refused with a message", r.returncode != 0 and "Traceback" not in (r.stdout + r.stderr),
      (r.stdout + r.stderr)[:200])

badf = TMP / "bad.json"
badf.write_text('{"a": 1}', encoding="utf-8")
r = run(WHEEL, badf, TMP / "bad.png")
check("not a chart json: refused with a message",
      r.returncode != 0 and "positions" in (r.stdout + r.stderr) and "Traceback" not in (r.stdout + r.stderr),
      (r.stdout + r.stderr)[:200])

r = run(WHEEL, cj, TMP / "z.png", "--size", 300)
check("small size still renders", r.returncode == 0, r.stdout + r.stderr)

# ---------------------------------------------------------------- docs
section("docs and hygiene")

skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
fm = re.match(r"^---\n(.*?)\n---\n", skill_md, re.S)
check("SKILL.md: yaml front matter", bool(fm), skill_md[:80])
if fm:
    fields = dict(re.findall(r"^(\w+):\s*(.+)$", fm.group(1), re.M))
    check("SKILL.md: name matches the directory", fields.get("name") == SKILL.name, fields.get("name"))
    check("SKILL.md: has a description", 10 <= len(fields.get("description", "")) <= 500, len(fields.get("description", "")))

readme = (SKILL / "README.md").read_text(encoding="utf-8")
refs = set(re.findall(r"(?:<base>/)?((?:scripts|references|assets)/[\w\-.]+\.(?:py|md|png))", readme + skill_md))
missing = sorted(p for p in refs if not (SKILL / p).exists())
check("docs: every referenced file exists", not missing, missing)

listed = set(re.findall(r"\|\s*`?([\w/\-.]+\.(?:py|md))`?\s*\|", readme))
actual = {str(p.relative_to(SKILL)).replace("\\", "/") for p in SKILL.rglob("*")
          if p.suffix in {".py", ".md"} and "__pycache__" not in str(p)}
actual -= {"README.md"}  # the table lives inside the README and does not list itself
check("README: file table matches what is on disk", listed == actual, sorted(listed ^ actual))

# spreads.md: the selection table and the sections must describe the same spreads
spreads = (SKILL / "references" / "spreads.md").read_text(encoding="utf-8")
sections = re.findall(r"^## (\d+)\. (.+?) / ", spreads, re.M)
nums = [int(n) for n, _ in sections]
names = [n.strip() for _, n in sections]
check("spreads: sections numbered 1..N without gaps",
      nums == list(range(1, len(nums) + 1)) and len(nums) == 14, nums)
table = spreads.split("## 1. 单张")[0]
chosen = [c.strip().split("（")[0].strip()
          for c in re.findall(r"^\|[^|]+\|([^|]+)\|[^|]*\|$", table, re.M)]
chosen = [c for c in chosen if c not in {"用哪个阵", "---"}]
check("spreads: every spread in the table has a section",
      set(chosen) == set(names), sorted(set(chosen) ^ set(names)))
check("spreads: 凯尔特十字 has ten positions",
      len(re.findall(r"^\d+\. \*\*", spreads.split("## 8. 凯尔特十字")[1].split("## 9.")[0], re.M)) == 10,
      "")
check("spreads: 关系阵 has five positions",
      len(re.findall(r"^\d+\. \*\*", spreads.split("## 9. 关系阵")[1].split("## 10.")[0], re.M)) == 5, "")
check("spreads: 六芒星 has seven positions",
      len(re.findall(r"^\d+\. \*\*", spreads.split("## 13. 六芒星")[1].split("## 14.")[0], re.M)) == 7, "")
check("spreads: 生命之树 has ten positions",
      len(re.findall(r"^\d+\. \*\*", spreads.split("## 14. 生命之树")[1].split("---")[0], re.M)) == 10, "")
check("spreads: 周阵 names seven days",
      all(d in spreads.split("## 11. 周阵")[1].split("## 12.")[0]
          for d in ("周一", "周二", "周三", "周四", "周五", "周六", "周日")), "")
check("spreads: 月阵 names four weeks",
      all(w in spreads.split("## 12. 月阵")[1].split("## 13.")[0]
          for w in ("第一周", "第二周", "第三周", "第四周")), "")
check("spreads: states the wait-for-full-set rule",
      "还差 K 个" in spreads and "只取前 N 个" in spreads, "")
check("spreads: covers all four ways a user can open",
      all(k in spreads for k in ("说了想测什么", "只点了阵名", "两样都说了", "什么都没说")), "")
check("SKILL.md: states the wait-for-full-set rule",
      "逐张解读" in skill_md and "还差 K 个" in skill_md and "只取前 N 个" in skill_md, "")
check("SKILL.md: tells the reader to follow the user's opening line",
      "接用户那一句" in skill_md and "只点了阵名" in skill_md, "")

# Personal markers live in .privacy-markers.txt, which is git-ignored: the repo
# ships the check but not the list. Without it, the scan says so instead of
# guessing at patterns that would themselves be a leak.
mk = SKILL / ".privacy-markers.txt"
if mk.exists():
    pat = "|".join(l.strip() for l in mk.read_text(encoding="utf-8").splitlines() if l.strip())
    markers = re.compile(pat)
    leaks = []
    for p in SKILL.rglob("*"):
        if not p.is_file() or p.suffix not in {".md", ".py", ".json", ".txt", ".yml",
                                               ".js", ".svg", ".ps1", ".sh", ".cmd"}:
            continue
        if p.name in {"test_skill.py", ".privacy-markers.txt"} or ".scratch" in p.parts:
            continue
        if "__pycache__" in str(p):
            continue
        try:
            if markers.search(p.read_text(encoding="utf-8", errors="ignore")):
                leaks.append(str(p))
        except OSError:
            pass
    check("privacy: no personal markers in the repo", not leaks, leaks)
else:
    check("privacy: skipped, no .privacy-markers.txt on this machine", True, "")

check("SKILL.md: states the shuffle rules", skill_md.count("riffle") + skill_md.count("洗") >= 3, "")
check("README: names the default ritual and how to change it",
      "--ritual" in readme and "classic" in readme, "")
check("README: names the default orb convention and how to change it",
      "--orbs" in readme and "weights" in readme, "")
check("SKILL.md: names both switches", "--ritual" in skill_md and "--orbs" in skill_md, "")
check("LICENSE: MIT", "MIT" in (SKILL / "LICENSE").read_text(encoding="utf-8")[:400], "")

fails = [n for n, ok, _ in rows if not ok]
print("\n" + "=" * 60)
print(f"{len(rows) - len(fails)}/{len(rows)} passed")

if not os.environ.get("TAROT_TEST_TMP"):
    import shutil
    shutil.rmtree(TMP, ignore_errors=True)

if fails:
    print("FAILED:")
    for n in fails:
        print("  - " + n)
    sys.exit(1)
