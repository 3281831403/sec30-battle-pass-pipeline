"""Season totals and tier lookup.

Every accepted row is credited into a (season, player) total, and each total is
cut into tiers once, so a request only reads a number.  The tier stops at the
season's last tier; the experience keeps counting beyond it.

The payload is one compact JSON document with a format tag, the rows as
positional arrays and the folded totals as sorted triples.  There is no
clock or random field in the document, so two dumps of one batch are byte
identical; the tiers are rebuilt from the totals on the way back in, and
encoding a decoded document reproduces the same bytes.
"""

from __future__ import annotations

import json

from . import MAX_TIER, TIER_STEP, Tally
from .ingest import credit

_MAGIC = "BPP1"


def tier_of(total):
    """Tier a total reaches, capped at the season's last tier."""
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
    """Write the index out as compact, deterministic bytes.

    The document carries the format tag, the accepted rows as positional
    arrays and the folded totals as sorted ``[season, player, total]``
    triples.  No capture time or other varying field is written.
    """
    payload = {
        "m": _MAGIC,
        "r": [[row["stamp"], row["player"], row["season"], row["xp"], row["source"]]
              for row in index["records"]],
        "t": [[season, player, total]
              for (season, player), (total, _tier) in sorted(index["totals"].items())],
    }
    return json.dumps(payload, separators=(",", ":"), sort_keys=True).encode("utf-8")


def decode(data):
    """Rebuild an index from :func:`encode` output; reject anything else."""
    try:
        payload = json.loads(bytes(data).decode("utf-8"))
    except (ValueError, UnicodeDecodeError, TypeError) as exc:
        raise ValueError("damaged payload") from exc
    if not isinstance(payload, dict) or payload.get("m") != _MAGIC:
        raise ValueError("unknown payload")
    raw_rows = payload.get("r")
    raw_totals = payload.get("t")
    if not isinstance(raw_rows, list) or not isinstance(raw_totals, list):
        raise ValueError("damaged payload")
    records = []
    for pos, row in enumerate(raw_rows):
        if not isinstance(row, list) or len(row) != 5:
            raise ValueError("damaged rows")
        records.append({
            "id": pos,
            "stamp": int(row[0]),
            "player": row[1],
            "season": row[2],
            "xp": int(row[3]),
            "source": row[4],
        })
    totals = {}
    for triple in raw_totals:
        if not isinstance(triple, list) or len(triple) != 3:
            raise ValueError("damaged totals")
        season, player, total = triple
        value = int(total)
        totals[(season, player)] = (value, tier_of(value))
    return {
        "records": records,
        "totals": totals,
        "seasons": sorted({season for season, _player in totals}),
        "players": sorted({player for _season, player in totals}),
    }
