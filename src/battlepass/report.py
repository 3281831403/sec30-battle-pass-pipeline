"""Run summary.

The summary carries exactly the eleven frozen columns; rendering is pure
JSON over those counters with no clock or random component, so two runs over
the same batch produce byte-identical text.
"""

from __future__ import annotations

import json

from . import __version__

FIELDS = ("accepted", "rejected", "reject_reasons", "records", "players",
          "queries", "rewards", "cache_hits", "cache_misses", "top_seasons",
          "version")

TOP_N = 3


def top_seasons(state, limit=TOP_N):
    """Busy seasons by folded credited experience, ties broken by tag."""
    season_xp = {}
    for (season, _player), (total, _tier) in state["index"]["totals"].items():
        season_xp[season] = season_xp.get(season, 0) + int(total)
    ranked = sorted(season_xp.items(), key=lambda kv: (-kv[1], kv[0]))
    return [season for season, _xp in ranked[:limit]]


def build(state):
    """Collect the counters for one run."""
    stats = state["stats"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": {
            code: int(count)
            for code, count in sorted(stats.get("reject_reasons", {}).items())
        },
        "records": len(state["records"]),
        "players": len(state["index"].get("players", ())),
        "queries": int(stats.get("queries", 0)),
        "rewards": int(stats.get("rewards", 0)),
        "cache_hits": int(state["cache"].hits),
        "cache_misses": int(state["cache"].misses),
        "top_seasons": top_seasons(state),
        "version": __version__,
    }


def render(report):
    """Render a summary as deterministic text."""
    return json.dumps(report, indent=1, sort_keys=True)
