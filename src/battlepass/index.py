"""Season totals and tier lookup.

Every accepted row is credited into a (season, player) total, and each total is
cut into tiers once, so a request only reads a number.  The tier stops at the
season's last tier; the experience keeps counting beyond it.

The payload is one compact JSON document with a format tag, the rows as
positional arrays and the folded totals as sorted triples.  Strings are pooled
into per-column tables and consecutive stamps are stored as deltas so the
document stays small.  The tiers are rebuilt from the totals on the way back in
and the pools are rebuilt in sorted order, so two dumps of one batch agree and
a dump of a decoded payload is byte for byte the same.
"""

from __future__ import annotations

import json

from . import MAX_TIER, TIER_STEP, Tally
from .ingest import credit

_MAGIC = "BPP1"


def tier_of(total):
    """Tier a total reaches, capped at the season's last."""
    return min(MAX_TIER, int(total) // TIER_STEP)


def assemble(records, tally=None):
    """Fold rows into one total and tier per (season, player)."""
    tally = tally if tally is not None else Tally()
    totals = {}
    for record in records:
        tally.add(1)
        key = (record["season"], record["player"])
        totals[key] = totals.get(key, 0) + credit(record["source"], record["xp"])
        tally.add(1)
    folded = {}
    for key, total in totals.items():
        folded[key] = (total, tier_of(total))
    return {
        "records": list(records),
        "totals": folded,
        "seasons": sorted({season for season, _player in totals}),
        "players": sorted({player for _season, player in totals}),
    }


def encode(index):
    """Write the index out as bytes; the bytes must not move between runs."""
    records = index["records"]
    totals = index["totals"]

    players = sorted({row["player"] for row in records}
                     | {player for _season, player in totals})
    seasons = sorted({row["season"] for row in records}
                     | {season for season, _player in totals})
    sources = sorted({row["source"] for row in records})
    player_at = {name: pos for pos, name in enumerate(players)}
    season_at = {name: pos for pos, name in enumerate(seasons)}
    source_at = {name: pos for pos, name in enumerate(sources)}

    rows = []
    previous = 0
    for row in records:
        stamp = int(row["stamp"])
        rows.append([stamp - previous, player_at[row["player"]],
                     season_at[row["season"]], int(row["xp"]),
                     source_at[row["source"]]])
        previous = stamp

    folded = [[season_at[season], player_at[player], int(total)]
              for (season, player), (total, _tier) in sorted(totals.items())]

    payload = {
        "m": _MAGIC,
        "p": players,
        "s": seasons,
        "x": sources,
        "r": rows,
        "t": folded,
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except Exception:
        raise ValueError("damaged payload")
    if not isinstance(payload, dict) or payload.get("m") != _MAGIC:
        raise ValueError("unknown payload")
    try:
        players = payload["p"]
        seasons = payload["s"]
        sources = payload["x"]
        rows = payload["r"]
        folded = payload["t"]
    except KeyError:
        raise ValueError("unknown payload")
    records = []
    stamp = 0
    for pos, row in enumerate(rows):
        stamp += int(row[0])
        records.append({
            "id": pos,
            "stamp": stamp,
            "player": players[row[1]],
            "season": seasons[row[2]],
            "xp": int(row[3]),
            "source": sources[row[4]],
        })
    totals = {}
    for season_pos, player_pos, total in folded:
        value = int(total)
        totals[(seasons[season_pos], players[player_pos])] = (value, tier_of(value))
    return {
        "records": records,
        "totals": totals,
        "seasons": sorted({season for season, _player in totals}),
        "players": sorted({player for _season, player in totals}),
    }
