"""Bounded store for handed out progress cards.

Keys are the pair a caller asks with.  The store keeps its own copy of every
card (including the reward list) and every read returns a fresh copy, so a
caller mutating a card it was handed can never reach the shelf or a later
answer.  Entries are evicted least-recently-used when the resident cap is
full; a capacity of zero keeps nothing.
"""

from __future__ import annotations

import copy


class Keep:
    """A small least-recently-used store with a resident cap."""

    def __init__(self, capacity=7):
        self.capacity = int(capacity)
        self._data = {}
        self.hits = 0
        self.misses = 0

    def get(self, key):
        if key in self._data:
            self.hits += 1
            card = self._data.pop(key)
            self._data[key] = card  # reinsert as the most recently used
            return _copy(card)
        self.misses += 1
        return None

    def put(self, key, card):
        if self.capacity <= 0:
            return
        stored = _copy(card)
        if key in self._data:
            self._data.pop(key)
        elif len(self._data) >= self.capacity:
            oldest = next(iter(self._data))
            del self._data[oldest]
        self._data[key] = stored

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)


def _copy(card):
    """Return a deep-enough independent copy of a card.

    Cards contain only strings, ints and a list of ints, so a shallow dict
    copy plus a copied reward list fully isolates the caller from the shelf.
    """
    result = dict(card)
    rewards = card.get("rewards")
    if isinstance(rewards, list):
        result["rewards"] = list(rewards)
    else:
        result["rewards"] = copy.deepcopy(rewards)
    return result
