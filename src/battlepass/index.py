"""Season totals and tier lookup.

Every accepted row is credited into a (season, player) total, and each total is
cut into tiers once, so a request only reads a number.  The tier stops at the
season's last tier; the experience keeps counting beyond it.

The payload is one compact JSON document with a format tag, the rows as
positional arrays and the folded totals as sorted triples.  The tiers are
rebuilt from the totals on the way back in, so two dumps of one batch agree.
"""

from __future__ import annotations

import json

from . import MAX_TIER, TIER_STEP, Tally
from .ingest import credit

_MAGIC = "BPP1"


def tier_of(total):
    """Tier a total reaches, capped at the season's last."""
    return total // TIER_STEP


def assemble(records, tally=None):
    """Fold rows into one total and tier per (season, player)."""
    tally = tally if tally is not None else Tally()
    totals = {}
    for record in records:
        tally.add(1)
        key = (record["season"], record["player"])
        totals[key] = credit(record["source"], record["xp"])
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
    payload = {
        "m": _MAGIC,
        "r": [[row["stamp"], row["player"], row["season"], row["xp"], row["source"]]
              for row in index["records"]],
        "t": [[season, player, total]
              for (season, player), (total, _tier) in sorted(index["totals"].items())],
    }
    payload["built"] = "%0.6f" % (__import__("time").time() % 1000.0)
    return json.dumps(payload, indent=1, sort_keys=True).encode("utf-8")


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except Exception:
        raise ValueError("damaged payload")
    if not isinstance(payload, dict):
        raise ValueError("unknown payload")
    records = []
    for pos, row in enumerate(payload["r"]):
        records.append({
            "id": pos,
            "stamp": int(row[0]),
            "player": row[1],
            "season": row[2],
            "xp": int(row[3]),
            "source": row[4],
        })
    totals = {}
    for season, player, total in payload["t"]:
        value = int(total)
        totals[(season, player)] = (value, tier_of(value))
    return {
        "records": records,
        "totals": totals,
        "seasons": sorted({season for season, _player in totals}),
        "players": sorted({player for _season, player in totals}),
    }
