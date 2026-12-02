#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
tarot.py — a transparent 78-card tarot dealing engine.

Stdlib only. Python 3.8+. Makes no network calls, uses no third-party packages.

Ritual (fixed for every session, never changed mid-reading):
  1. SHUFFLE   riffle shuffle x7  (two halves, cards interleave)
  2. CUT       split into three piles, recombined x3  (order randomised)
  3. ORIENT    after shuffling, each card's upright/reversed facing is fixed
  4. FAN       78 cards face down, slots numbered 1..78
  5. DRAW      the QUERENT names a slot number; that card is REMOVED
               (no replacement — a number can never be drawn twice)
  6. LAY OUT   order of drawing == order of positions in the spread

Nobody can be dealt cards on the querent's behalf: the numbers must come from
the querent. See SKILL.md.

Commands
  new                    start a session (shuffle + cut + fan), save state
  fan                    show the current fan summary (never reveals cards)
  draw 7 11 17 ...       draw those slots in order and lay them out
  last                   reprint the most recent layout
  cards                  list the whole deck
  selftest               verify the deck and the no-replacement rule

Common options
  --state PATH           state file (default: .tarot_state.json)
  --seed N               DEMO ONLY, reproducible shuffle. Never use for a real reading.

Exit codes: 0 ok, 1 refused (invalid or repeated slot, missing state).
"""

import argparse
import hashlib
import json
import os
import random
import sys
from datetime import datetime

# ---------------------------------------------------------------- deck

MAJOR = [
    ("The Fool", "愚者"), ("The Magician", "魔术师"), ("The High Priestess", "女祭司"),
    ("The Empress", "女皇"), ("The Emperor", "皇帝"), ("The Hierophant", "教皇"),
    ("The Lovers", "恋人"), ("The Chariot", "战车"), ("Strength", "力量"),
    ("The Hermit", "隐者"), ("Wheel of Fortune", "命运之轮"), ("Justice", "正义"),
    ("The Hanged Man", "倒吊人"), ("Death", "死神"), ("Temperance", "节制"),
    ("The Devil", "恶魔"), ("The Tower", "塔"), ("The Star", "星星"),
    ("The Moon", "月亮"), ("The Sun", "太阳"), ("Judgement", "审判"),
    ("The World", "世界"),
]

SUITS = [
    ("W", "Wands", "权杖", "fire"),
    ("C", "Cups", "圣杯", "water"),
    ("S", "Swords", "宝剑", "air"),
    ("P", "Pentacles", "星币", "earth"),
]

RANKS = [
    ("Ace", "A"), ("Two", "二"), ("Three", "三"), ("Four", "四"), ("Five", "五"),
    ("Six", "六"), ("Seven", "七"), ("Eight", "八"), ("Nine", "九"), ("Ten", "十"),
    ("Page", "侍从"), ("Knight", "骑士"), ("Queen", "王后"), ("King", "国王"),
]

DEFAULT_STATE = ".tarot_state.json"


def build_deck():
    """Return the canonical 78-card deck as list of dicts."""
    deck = []
    for i, (en, zh) in enumerate(MAJOR):
        deck.append({"id": f"M-{i}", "en": en, "zh": zh, "suit": "major",
                     "element": "spirit", "rank": None})
    for code, en_suit, zh_suit, element in SUITS:
        for i, (en_rank, zh_rank) in enumerate(RANKS):
            deck.append({"id": f"{code}-{i}", "en": f"{en_rank} of {en_suit}",
                         "zh": f"{zh_suit}{zh_rank}", "suit": en_suit.lower(),
                         "element": element, "rank": en_rank})
    assert len(deck) == 78 and len({c["id"] for c in deck}) == 78
    return deck


DECK_BY_ID = {c["id"]: c for c in build_deck()}


def card_info(cid):
    c = DECK_BY_ID[cid]
    return {
        "id": c["id"],
        "zh": c["zh"],
        "en": c["en"],
        "arcana": "major" if c["suit"] == "major" else "minor",
        "element": c["element"],
    }


# ---------------------------------------------------------------- shuffle

def riffle(ids, rng):
    """One riffle shuffle: split off a near-half, then interleave both halves."""
    n = len(ids)
    lo, hi = max(20, n // 2 - 9), min(n - 20, n // 2 + 9)
    cut = rng.randint(lo, hi)
    left, right = ids[:cut], ids[cut:]
    out, i, j = [], 0, 0
    while i < len(left) or j < len(right):
        if i >= len(left):
            out.append(right[j]); j += 1
        elif j >= len(right):
            out.append(left[i]); i += 1
        elif rng.random() < 0.5:
            out.append(left[i]); i += 1
        else:
            out.append(right[j]); j += 1
    return out


def cut(ids, rng):
    """Cut into three piles and recombine them in a random order."""
    n = len(ids)
    a = rng.randint(18, 30)
    b = rng.randint(a + 20, min(a + 40, n - 1))
    piles = [ids[:a], ids[a:b], ids[b:]]
    rng.shuffle(piles)
    return [c for p in piles for c in p]


# How many riffles, how many cuts, and whether cards may land reversed. The
# numbers themselves are custom rather than law — what matters is that the same
# set gets used for a whole reading and that the reading can be replayed. These
# are the versions a person asking for a reading most likely expects.
RITUALS = {
    "classic": (7, 3, True),      # default: seven shuffles, three cuts, reversals on
    "quick": (3, 1, True),        # a short reading, three shuffles, one cut
    "upright": (7, 3, False),     # no reversals: every card lands upright
}
DEFAULT_RITUAL = "classic"
RITUAL_NOTE = {
    "classic": "riffle x7 -> cut x3 -> orient -> fan 1..78",
    "quick": "riffle x3 -> cut x1 -> orient -> fan 1..78",
    "upright": "riffle x7 -> cut x3 -> all upright -> fan 1..78",
}


def new_session(state_path, seed=None, ritual=DEFAULT_RITUAL):
    if ritual not in RITUALS:
        raise SystemExit(f"unknown ritual {ritual!r}; pick one of {', '.join(RITUALS)}")
    shuffles, cuts, reversals = RITUALS[ritual]
    rng = random.SystemRandom() if seed is None else random.Random(seed)
    ids = [c["id"] for c in build_deck()]
    for _ in range(shuffles):
        ids = riffle(ids, rng)
    for _ in range(cuts):
        ids = cut(ids, rng)
    oris = ["upright", "reversed"] if reversals else ["upright"]
    fan = [{"slot": i + 1, "id": cid, "ori": rng.choice(oris)}
           for i, cid in enumerate(ids)]
    digest = hashlib.sha256(
        "|".join(f'{c["slot"]}:{c["id"]}:{c["ori"]}' for c in fan).encode("utf-8")
    ).hexdigest()[:16]
    state = {
        "session": datetime.now().strftime("%Y%m%d-%H%M%S"),
        "ritual": ritual,
        "procedure": RITUAL_NOTE[ritual],
        "seed": seed,
        "digest": digest,
        "fan": fan,
        "drawn": [],
        "layouts": [],
    }
    _save(state, state_path)
    return state


# ---------------------------------------------------------------- io

def _save(state, path):
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(state, fh, ensure_ascii=False, indent=1)


def _load(path):
    if not os.path.exists(path):
        raise SystemExit(f"no session at {path} — run `tarot.py new` first")
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def out(text=""):
    sys.stdout.write(text + "\n")


# ---------------------------------------------------------------- draw

def draw(nums, state_path):
    """Draw slots in the given order. Returns (layout, error_or_None)."""
    state = _load(state_path)
    taken = set(state.get("drawn", []))
    layout = []
    for raw in nums:
        try:
            n = int(raw)
        except ValueError:
            return None, f"slot {raw!r} is not a number"
        if not 1 <= n <= 78:
            return None, f"slot {n} is outside the fan (1-78)"
        if n in taken:
            return None, (f"slot {n} was already drawn — cards are not replaced. "
                          f"Pick another number.")
        card = state["fan"][n - 1]
        taken.add(n)
        info = card_info(card["id"])
        layout.append({
            "pos": len(state.get("drawn", [])) + len(layout) + 1,
            "slot": n,
            "zh": info["zh"],
            "en": info["en"],
            "arcana": info["arcana"],
            "element": info["element"],
            "ori": card["ori"],
        })
    state["drawn"] = sorted(taken)
    state["layouts"].append(layout)
    _save(state, state_path)
    return layout, None


# ---------------------------------------------------------------- commands

def cmd_new(args):
    st = new_session(args.state, args.seed, getattr(args, "ritual", DEFAULT_RITUAL))
    out(f"session {st['session']}  digest {st['digest']}  cards 78  drawn 0/78")
    out(f"ritual {st['ritual']}: {st['procedure']}")
    if args.seed is not None:
        out("WARNING: --seed is for demos only. A seeded draw is reproducible and")
        out("         therefore not a reading. Re-run `new` without --seed.")


def cmd_fan(args):
    st = _load(args.state)
    taken = set(st.get("drawn", []))
    out(f"session {st['session']}  digest {st['digest']}  drawn {len(taken)}/78")
    out("")
    out("  face down. A slot already drawn carries an x in its bracket.")
    row = []
    for slot in range(1, 79):
        row.append(f"{slot:>2}[{'x' if slot in taken else ' '}]")
        if len(row) == 8:
            out("  " + " ".join(row))
            row = []
    if row:
        out("  " + " ".join(row))


def cmd_draw(args):
    slots = list(args.slots)
    expect = getattr(args, "expect", None)
    if expect:
        if len(slots) < expect:
            out(f"spread takes {expect} cards, got {len(slots)}. "
                f"Need {expect - len(slots)} more — nothing is drawn until the set is complete.")
            raise SystemExit(2)
        if len(slots) > expect:
            out(f"spread takes {expect} cards; using the first {expect} and dropping "
                f"{len(slots) - expect}: " + " ".join(slots[expect:]))
            slots = slots[:expect]
    layout, err = draw(slots, args.state)
    if err:
        sys.stderr.write(err + "\n")
        raise SystemExit(1)
    for row in layout:
        ori = "正位 Upright" if row["ori"] == "upright" else "逆位 Reversed"
        out(f'{row["pos"]:>2}. slot {row["slot"]:>2}  '
            f'{row["zh"]:<6} {row["en"]:<24} {ori}')


def cmd_last(args):
    st = _load(args.state)
    if not st.get("layouts"):
        out("no layout yet")
        return
    for row in st["layouts"][-1]:
        ori = "正位 Upright" if row["ori"] == "upright" else "逆位 Reversed"
        out(f'{row["pos"]:>2}. slot {row["slot"]:>2}  '
            f'{row["zh"]:<6} {row["en"]:<24} {ori}')


def cmd_cards(args):
    for n, c in enumerate(build_deck(), 1):
        out(f"{n:>2}. {c['zh']:<6} {c['en']}")


def cmd_selftest(args):
    ok = True
    deck = build_deck()
    out(f"deck size ............ {len(deck)} ({'ok' if len(deck) == 78 else 'FAIL'})")
    ok &= len(deck) == 78
    uniq = len({c["id"] for c in deck})
    out(f"unique ids ........... {uniq} ({'ok' if uniq == 78 else 'FAIL'})")
    ok &= uniq == 78

    st = new_session(args.state, seed=1234)
    fan_ids = {f["id"] for f in st["fan"]}
    slots = [f["slot"] for f in st["fan"]]
    out(f"fan unique cards ..... {len(fan_ids)} ({'ok' if len(fan_ids) == 78 else 'FAIL'})")
    ok &= len(fan_ids) == 78
    out(f"fan slots 1..78 ...... {'ok' if slots == list(range(1, 79)) else 'FAIL'}")
    ok &= slots == list(range(1, 79))
    ups = sum(1 for f in st["fan"] if f["ori"] == "upright")
    out(f"orientation mix ...... {ups} upright / {78 - ups} reversed "
        f"({'ok' if ups + (78 - ups) == 78 else 'FAIL'})")

    layout, err = draw(["5", "5"], args.state)
    refused = err is not None and "already drawn" in err
    out(f"no replacement ....... {'ok (second 5 refused)' if refused else 'FAIL'}")
    ok &= refused

    layout, err = draw(["79"], args.state)
    refused = err is not None and "outside the fan" in err
    out(f"range guard .......... {'ok (79 refused)' if refused else 'FAIL'}")
    ok &= refused

    layout, err = draw(["1", "2", "3"], args.state)
    out(f"ordered draw ......... {'ok' if layout and [r['pos'] for r in layout] == [1, 2, 3] else 'FAIL'}")
    ok &= bool(layout) and [r["pos"] for r in layout] == [1, 2, 3]

    os.remove(args.state)
    out("")
    out("RESULT: " + ("PASS" if ok else "FAIL"))
    raise SystemExit(0 if ok else 1)


def main(argv=None):
    p = argparse.ArgumentParser(
        description="78-card tarot engine — deal honestly, draw by slot number.",
        epilog="Entertainment only. Not prediction, not advice. See SKILL.md.",
    )
    p.add_argument("--state", default=DEFAULT_STATE, help="state file")
    p.add_argument("--seed", type=int, default=None,
                   help="demo only: reproducible shuffle (never for a real reading)")
    sub = p.add_subparsers(dest="cmd")
    n = sub.add_parser("new", help="shuffle, cut, fan — start a session")
    n.add_argument("--ritual", default=DEFAULT_RITUAL, choices=list(RITUALS),
                   help="shuffle convention: classic (default, 7 riffles + 3 cuts, "
                        "reversals on) | quick (3+1) | upright (7+3, no reversals)")
    sub.add_parser("fan", help="show fan summary")
    d = sub.add_parser("draw", help="draw slot numbers, in order")
    d.add_argument("slots", nargs="+")
    d.add_argument("--expect", type=int, metavar="N",
                   help="how many cards the spread needs: refuses a short set, "
                        "truncates a long one")
    sub.add_parser("last", help="reprint the last layout")
    sub.add_parser("cards", help="list the deck")
    sub.add_parser("selftest", help="verify engine invariants")
    args = p.parse_args(argv)

    table = {"new": cmd_new, "fan": cmd_fan, "draw": cmd_draw, "last": cmd_last,
             "cards": cmd_cards, "selftest": cmd_selftest}
    if args.cmd not in table:
        p.print_help()
        return 0
    table[args.cmd](args)
    return 0


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit(main())
