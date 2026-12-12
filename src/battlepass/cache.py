"""Bounded store for handed out progress cards.

Keys are the pair a caller asks with.  A stored card is never handed out by
reference: the store keeps its own copy, including the reward list, and every
read returns a fresh one.  A capacity of zero keeps nothing.
"""

from __future__ import annotations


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
            self._data[key] = card
            return _copy(card)
        self.misses += 1
        return None

    def put(self, key, card):
        if self.capacity <= 0:
            return
        if key in self._data:
            del self._data[key]
        elif len(self._data) >= self.capacity:
            oldest = next(iter(self._data))
            del self._data[oldest]
        self._data[key] = _copy(card)

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)


def _copy(card):
    result = dict(card)
    result["rewards"] = list(card["rewards"])
    return result
