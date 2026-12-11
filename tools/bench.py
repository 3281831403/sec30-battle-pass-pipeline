"""Print the current value of every counted target next to its threshold.

Run from the repository root::

    python tools/bench.py

The batch is generated here, so the numbers move only when the implementation
moves.  Each line is one target: current value, comparison, threshold, verdict.
The last line repeats the readings in machine readable form.
"""

from __future__ import annotations

import json
import random
import re
import sys
import tracemalloc
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from battlepass import Tally, index, pipeline  # noqa: E402

SOURCES = ("match", "quest", "event", "booster")
TIER_STEP = 1000
MAX_TIER = 50
REWARD_TIERS = (1, 3, 5, 8, 12, 18, 25, 32, 40, 50)
SEASONS = tuple("s-%02d" % n for n in (1, 2, 3, 4, 5, 6))
PLAYERS = tuple("bp-%05d" % n for n in (10234, 10251, 10278, 10296,
                                        10311, 10340, 10368, 10385))
BAD_CODES = ("bad_fields", "bad_fields", "bad_fields", "bad_stamp", "bad_stamp",
             "bad_stamp", "bad_player", "bad_player", "bad_season", "bad_season",
             "bad_xp", "bad_xp", "bad_xp", "bad_source", "bad_source",
             "bad_source")

_PLAYER = re.compile(r"bp-[0-9]{5}\Z")
_SEASON = re.compile(r"s-[0-9]{2}\Z")


def credit(source, xp):
    return xp * 2 if source == "booster" else xp


def make_lines(seed, n):
    """Deterministic batch of experience rows."""
    rng = random.Random(seed)
    stamp = 1710000000
    out = []
    for _ in range(n):
        stamp += rng.randint(1, 4)
        out.append("%d|%s|%s|%d|%s" % (
            stamp, rng.choice(PLAYERS), rng.choice(SEASONS),
            rng.randint(10, 500), rng.choice(SOURCES)))
    return out


def bad_rows():
    """Sixteen broken rows across the six refusal codes."""
    b = "bp-10234"
    s = "1710000000"
    return [
        "no-pipes-here",
        "%s|%s|s-01|120" % (s, b),
        "%s|%s|s-01|120|match|extra" % (s, b),
        "17100000|%s|s-01|120|match" % b,
        "1950000000|%s|s-01|120|match" % b,
        "17100000x0|%s|s-01|120|match" % b,
        "%s|player-1|s-01|120|match" % s,
        "%s|bp-123|s-01|120|match" % s,
        "%s|%s|s-1|120|match" % (s, b),
        "%s|%s|S-01|120|match" % (s, b),
        "%s|%s|s-01|0|match" % (s, b),
        "%s|%s|s-01|501|match" % (s, b),
        "%s|%s|s-01|x|match" % (s, b),
        "%s|%s|s-01|120|Booster" % (s, b),
        "%s|%s|s-01|120|bonus" % (s, b),
        "%s|%s|s-01|120|" % (s, b),
    ]


def batch_with_rejects(seed, total, bad):
    good = make_lines(seed, total - bad)
    half = len(good) // 2
    noisy = [row for row, _ in (list(zip(bad_rows(), BAD_CODES)) * (bad // 16 + 1))[:bad]]
    return good[:half] + noisy + good[half:]


def parse_reference(lines):
    """Independent reading of a batch, used as ground truth."""
    records = []
    for line in lines:
        parts = line.strip().split("|")
        if len(parts) != 5:
            continue
        stamp_text, player, season, xp_text, source = [p.strip() for p in parts]
        if len(stamp_text) != 10 or not stamp_text.isdigit():
            continue
        stamp = int(stamp_text)
        if not 1600000000 <= stamp <= 1900000000:
            continue
        if not _PLAYER.match(player):
            continue
        if not _SEASON.match(season):
            continue
        if not xp_text.isdigit():
            continue
        xp = int(xp_text)
        if not 10 <= xp <= 500:
            continue
        if source not in SOURCES:
            continue
        records.append({"id": len(records), "stamp": stamp, "player": player,
                        "season": season, "xp": xp, "source": source})
    return records


def reference_totals(records):
    totals = {}
    for row in records:
        key = (row["season"], row["player"])
        totals[key] = totals.get(key, 0) + credit(row["source"], row["xp"])
    return totals


def reference_progress(records, season, player):
    total = reference_totals(records).get((season, player), 0)
    tier = min(MAX_TIER, total // TIER_STEP)
    next_at = total if tier >= MAX_TIER else (tier + 1) * TIER_STEP
    return {
        "season": season,
        "player": player,
        "xp": total,
        "tier": tier,
        "next": next_at,
        "rewards": [step for step in REWARD_TIERS if step <= tier],
    }


def spec_at(season, player):
    return {"season": season, "player": player}


def make_specs(seed, n):
    rng = random.Random(seed)
    return [spec_at(rng.choice(SEASONS), rng.choice(PLAYERS)) for _ in range(n)]


def score(got, want):
    return 1.0 if got == want else 0.0


BAD_SPECS = [
    "not a request",
    None,
    17,
    {},
    {"season": SEASONS[0]},
    {"season": SEASONS[0], "player": PLAYERS[0], "extra": 1},
    {"season": "", "player": PLAYERS[0]},
    {"season": "s-1", "player": PLAYERS[0]},
    {"season": "S-01", "player": PLAYERS[0]},
    {"season": 3, "player": PLAYERS[0]},
    {"season": SEASONS[0], "player": ""},
    {"season": SEASONS[0], "player": "bp-123"},
    {"season": SEASONS[0], "player": "bp-123456"},
    {"season": SEASONS[0], "player": "player-1"},
    {"season": SEASONS[0], "player": 42},
    {"season": SEASONS[0], "player": PLAYERS[0].upper()},
]


CORPUS = 400
BAD = 16
QUERIES = 34
CAPACITY = 7
LARGE_CORPUS = 4000
LARGE_BAD = 160
LARGE_QUERIES = 340

THRESH = {'ACC_MIN': 0.95, 'PROGRESS_MAX': 95, 'PROGRESS_MANY_MAX': 95, 'MISS_MAX': 13, 'WARM_MAX': 0.05, 'BYTES_MAX': 18759, 'INTAKE_MAX': 1630, 'LARGE_PROGRESS_MAX': 2614, 'LARGE_BYTES_MAX': 176075, 'LARGE_PEAK': 2821810}


def measure():
    rows = []
    lines = batch_with_rejects(41, CORPUS, BAD)
    records = parse_reference(lines)

    intake = Tally()
    state = pipeline.build(lines, capacity=CAPACITY, tally=intake)
    report = pipeline.summarize(state)
    rows.append(("intake units", intake.units, "<=", THRESH["INTAKE_MAX"]))
    rows.append(("accepted", report["accepted"], "==", CORPUS - BAD))
    rows.append(("rejected", report["rejected"], "==", BAD))
    rows.append(("payload bytes", len(index.encode(state["index"])), "<=", THRESH["BYTES_MAX"]))

    scored = pipeline.build(lines, capacity=CAPACITY)
    asked = make_specs(101, QUERIES)
    hits = 0
    for spec in asked:
        if pipeline.progress(scored, spec)["progress"] == reference_progress(
                records, spec["season"], spec["player"]):
            hits += 1
    rows.append(("card accuracy", round(hits / QUERIES, 4), ">=", THRESH["ACC_MIN"]))

    counted = pipeline.build(batch_with_rejects(21, CORPUS, BAD), capacity=CAPACITY)
    for spec in make_specs(31, QUERIES):
        pipeline.progress(counted, spec)
    rows.append(("progress units", counted["tally"].units, "<=", THRESH["PROGRESS_MAX"]))

    warm = pipeline.build(batch_with_rejects(21, CORPUS, BAD), capacity=CAPACITY)
    for spec in make_specs(31, QUERIES):
        pipeline.progress(warm, spec)
        pipeline.progress(warm, spec)
    rows.append(("asked twice", warm["tally"].units, "<=", THRESH["PROGRESS_MANY_MAX"]))

    warm2 = pipeline.build(lines, capacity=CAPACITY)
    hot = [spec_at(SEASONS[step % 3], PLAYERS[step % 5]) for step in range(5)]
    before = warm2["tally"].units
    first = [pipeline.progress(warm2, spec)["progress"] for spec in hot]
    first_cost = warm2["tally"].units - before
    before = warm2["tally"].units
    second = [pipeline.progress(warm2, spec)["progress"] for spec in hot]
    second_cost = warm2["tally"].units - before
    ratio = 0.0 if not first_cost else second_cost / first_cost
    rows.append(("warm ratio", round(ratio, 4), "<=", THRESH["WARM_MAX"]))
    rows.append(("warm identical", 1 if first == second else 0, "==", 1))

    big_lines = batch_with_rejects(71, LARGE_CORPUS, LARGE_BAD)
    big_records = parse_reference(big_lines)
    big = pipeline.build(big_lines, capacity=CAPACITY)
    big_hits = 0
    for spec in make_specs(201, LARGE_QUERIES):
        if pipeline.progress(big, spec)["progress"] == reference_progress(
                big_records, spec["season"], spec["player"]):
            big_hits += 1
    rows.append(("tenfold cards", round(big_hits / LARGE_QUERIES, 4), ">=", THRESH["ACC_MIN"]))
    rows.append(("tenfold units", big["tally"].units, "<=", THRESH["LARGE_PROGRESS_MAX"]))

    tracemalloc.start()
    heavy = pipeline.build(big_lines, capacity=CAPACITY)
    payload = index.encode(heavy["index"])
    for spec in make_specs(202, 120):
        pipeline.progress(heavy, spec)
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    rows.append(("tenfold payload", len(payload), "<=", THRESH["LARGE_BYTES_MAX"]))
    rows.append(("tenfold peak", peak, "<=", THRESH["LARGE_PEAK"]))

    faulty = pipeline.build(bad_rows(), capacity=CAPACITY)
    broken = pipeline.summarize(faulty)
    rows.append(("faulty refused", broken["rejected"], "==", 16))

    probe = pipeline.build(make_lines(22, 80), capacity=CAPACITY)
    leaked = 0
    for spec in BAD_SPECS[:12]:
        try:
            if pipeline.progress(probe, spec).get("ok"):
                leaked += 1
        except Exception:
            leaked += 1
    rows.append(("invalid accepted", leaked, "==", 0))

    one = pipeline.build(lines, capacity=CAPACITY)
    two = pipeline.build(lines, capacity=CAPACITY)
    rows.append(("same payload", 1 if index.encode(one["index"]) == index.encode(two["index"]) else 0, "==", 1))
    rows.append(("same summary", 1 if pipeline.text(one) == pipeline.text(two) else 0, "==", 1))
    rows.append(("summary keys", len(pipeline.summarize(one)), "==", 11))
    return rows


def main():
    print("%-20s %14s   %-12s %s" % ("target", "value", "threshold", "verdict"))
    failures = 0
    try:
        measured = measure()
    except Exception as exc:  # pragma: no cover - the shipped build can raise
        print("measurement failed: %r" % (exc,))
        return 1
    metrics = {}
    for name, value, op, limit in measured:
        if op == "<=":
            ok = value <= limit
        elif op == ">=":
            ok = value >= limit
        else:
            ok = value == limit
        failures += 0 if ok else 1
        metrics[name] = value
        print("%-20s %14s   %-12s %s" % (name, value, op + " " + str(limit),
                                         "PASS" if ok else "FAIL"))
    print("\n%d/%d targets met" % (len(measured) - failures, len(measured)))
    print("METRICS " + json.dumps(metrics, sort_keys=True))
    return 0 if not failures else 1


if __name__ == "__main__":
    raise SystemExit(main())
