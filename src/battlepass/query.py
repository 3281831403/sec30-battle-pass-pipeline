"""Request checking and progress assembly.

A request is exactly ``{"season", "player"}``: a season tag matching
``s-\\d{2}`` and a player handle matching ``bp-\\d{5}``, with no extra keys.
A refused request is not a query: :func:`check` is pure and the pipeline never
reaches the card stage for it, so it moves no counter and warms no entry.

A player with no row in the season still has a card: zero experience, the
first tier still ahead, no reward unlocked.  The card is read from the folded
totals, so asking twice or asking in another order changes nothing.  Every
card handed out is an independent copy; mutating it cannot move the stored
card or any later answer.
"""

from __future__ import annotations

from . import Tally, progress_card
from .ingest import _PLAYER, _SEASON

FIELDS = ("season", "player")


def check(spec):
    """Return ``(ok, reason)`` for a request; never touches any state."""
    if not isinstance(spec, dict):
        return False, "bad_spec"
    if set(spec.keys()) != set(FIELDS):
        return False, "bad_fields"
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
        # Keep.get already returns a fresh copy of the shelf card.
        return cached
    total = index["totals"].get(key, (0, 0))[0]
    tally.add(1)
    card = progress_card(season, player, total)
    tally.add(1 + len(card["rewards"]))
    keep.put(key, card)
    return _copy(card)


def _copy(card):
    result = dict(card)
    result["rewards"] = list(card["rewards"])
    return result
