"""Season tier progress for one title's battle pass.

The shapes below are the frozen contract:

    Record   = {"id": int, "stamp": int, "player": str, "season": str,
                "xp": int, "source": str}
    Progress = {"season": str, "player": str, "xp": int, "tier": int,
                "next": int, "rewards": [int, ...]}
    Request  = {"season": str, "player": str}

Experience from a booster source counts double; every other source counts at
face value.  A player climbs one tier per thousand experience up to the
season's last tier, and each tier named in the reward table unlocks its badge
once the climb reaches it.

Work is billed to the tally a caller passes; without one the stage bills a
throw-away tally.
"""

from __future__ import annotations

__all__ = ["Tally", "SOURCES", "REWARD_TIERS", "TIER_STEP", "MAX_TIER", "__version__"]

__version__ = "7"

SOURCES = ("match", "quest", "event", "booster")
TIER_STEP = 1000
MAX_TIER = 50
REWARD_TIERS = (1, 3, 5, 8, 12, 18, 25, 32, 40, 50)


class Tally:
    """Accumulates abstract work units for one call."""

    __slots__ = ("units",)

    def __init__(self):
        self.units = 0

    def add(self, amount=1):
        amount = int(amount)
        if amount > 0:
            self.units += amount

    def reset(self):
        self.units = 0

    def __repr__(self):  # pragma: no cover - debugging aid
        return "Tally(units=%d)" % self.units
