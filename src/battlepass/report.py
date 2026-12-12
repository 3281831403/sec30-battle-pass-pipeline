"""Run summary.

The summary is a fixed column set; nothing in it depends on the wall clock, so
the same batch renders the same text every time.  ``top_seasons`` names the
seasons carrying the most credited experience, the season tag breaking ties.
"""

from __future__ import annotations

import json

FIELDS = ("accepted", "rejected", "reject_reasons", "records", "players",
          "queries", "rewards", "cache_hits", "cache_misses", "top_seasons",
          "version")

TOP_N = 3


def build(state):
    """Collect the counters for one run."""
    stats = state["stats"]
    index_obj = state["index"]
    return {
        "accepted": int(stats.get("accepted", 0)),
        "rejected": int(stats.get("rejected", 0)),
        "reject_reasons": {
            code: int(count)
            for code, count in sorted(stats.get("reject_reasons", {}).items())
        },
        "records": len(state["records"]),
        "players": len(index_obj["players"]),
        "queries": int(stats.get("queries", 0)),
        "rewards": int(stats.get("rewards", 0)),
        "cache_hits": int(state["cache"].hits),
        "cache_misses": int(state["cache"].misses),
        "top_seasons": _top_seasons(index_obj),
        "version": _version(),
    }


def _version():
    from . import __version__
    return __version__


def _top_seasons(index_obj):
    per_season = {}
    for (season, _player), (total, _tier) in index_obj["totals"].items():
        per_season[season] = per_season.get(season, 0) + total
    ranked = sorted(per_season.items(), key=lambda item: (-item[1], item[0]))
    return [season for season, _total in ranked[:TOP_N]]


def render(report):
    """Render a summary as text."""
    return json.dumps(report, indent=1, sort_keys=True)
