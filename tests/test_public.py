"""Public checks for sec30-battle-pass-pipeline.

The batch is generated here, so a failure is reproducible.  Nothing here
measures a budget; these checks pin the contract every counted target rests on:
what a batch reports about itself, what a progress card looks like, that a card
agrees with an independent reading, that a broken row never reaches the totals,
and that the run summary carries every fixed entry.
"""

from __future__ import annotations

import json
import random
import re

from battlepass import pipeline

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
CAPACITY = 7


def test_batch_counts_clean_and_broken_rows():
    lines = make_lines(11, 46) + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 46
    assert report["rejected"] == 16
    assert report["records"] == 46
    assert sum(report["reject_reasons"].values()) == 16


def test_progress_shape_and_repeatability():
    lines = make_lines(12, 150)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    asks = make_specs(12, 6)
    for spec in asks:
        answer = pipeline.progress(state, spec)
        assert answer["ok"] is True
        card = answer["progress"]
        assert set(card) == {"season", "player", "xp", "tier", "next", "rewards"}
        assert card["season"] == spec["season"]
        assert card["player"] == spec["player"]
        assert isinstance(card["tier"], int) and 0 <= card["tier"] <= MAX_TIER
        assert isinstance(card["rewards"], list)
        assert card == reference_progress(records, spec["season"], spec["player"])
        assert pipeline.progress(state, spec)["progress"] == card


def test_cards_follow_independent_reading():
    lines = make_lines(13, 220)
    records = parse_reference(lines)
    state = pipeline.build(lines)
    for spec in make_specs(13, 12):
        card = pipeline.progress(state, spec)["progress"]
        assert card == reference_progress(records, spec["season"], spec["player"]), spec


def test_broken_rows_stay_out_of_the_payload():
    good = make_lines(14, 24)
    poison = "1710000000|bp-10234|s-01|120|zzzpoison"
    lines = good[:12] + [poison] + good[12:] + bad_rows()
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert report["accepted"] == 24
    assert report["rejected"] == 17
    assert report["records"] == 24
    from battlepass import index
    assert "zzzpoison" not in index.encode(state["index"]).decode("utf-8", "replace")


def test_summary_column_set():
    lines = make_lines(15, 60)
    state = pipeline.build(lines)
    report = pipeline.summarize(state)
    assert set(report) == {
        "accepted", "rejected", "reject_reasons", "records", "players",
        "queries", "rewards", "cache_hits", "cache_misses", "top_seasons",
        "version",
    }
    assert report["version"] == "7"
    assert report["accepted"] == 60
    assert isinstance(report["top_seasons"], list)
    assert len(report["top_seasons"]) <= 3
    rendered = pipeline.text(state)
    assert json.loads(rendered)["accepted"] == 60
