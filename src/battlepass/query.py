"""Request checking and progress assembly.

A request is exactly ``{"season", "player"}``: a season tag and a player
handle.  A refused request is not a query: it moves no counter and warms no
entry.

A player with no row in the season still has a card: zero experience, the first
tier still ahead, no reward unlocked.  The card is read from the folded totals,
so asking twice or asking in another order changes nothing.
"""

from __future__ import annotations

from . import MAX_TIER, REWARD_TIERS, TIER_STEP, Tally
from .ingest import _PLAYER, _SEASON

FIELDS = ("season", "player")
_WANTED = frozenset(FIELDS)


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if frozenset(spec) != _WANTED:
        return False, "bad_spec"
    season = spec["season"]
    player = spec["player"]
    if not isinstance(season, str) or not _SEASON.match(season):
        return False, "bad_season"
    if not isinstance(player, str) or not _PLAYER.match(player):
        return False, "bad_player"
    return True, ""


def progress(index, keep, spec, tally=None):
    """Return a progress card for an already checked request."""
    tally = tally if tally is not None else Tally()
    season = spec["season"]
    player = spec["player"]
    key = (season, player)
    cached = keep.get(key)
    if cached is not None:
        return cached
    total, tier = index["totals"].get(key, (0, 0))
    tally.add(1)
    next_at = total if tier >= MAX_TIER else (tier + 1) * TIER_STEP
    rewards = [step for step in REWARD_TIERS if step <= tier]
    card = {
        "season": season,
        "player": player,
        "xp": total,
        "tier": tier,
        "next": next_at,
        "rewards": rewards,
    }
    tally.add(1 + len(rewards))
    keep.put(key, card)
    return _copy(card)


def _copy(card):
    result = dict(card)
    result["rewards"] = list(card["rewards"])
    return result
