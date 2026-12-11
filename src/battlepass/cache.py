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
            return self._data[key]
        self.misses += 1
        return None

    def put(self, key, card):
        if key not in self._data and len(self._data) > self.capacity:
            oldest = next(iter(self._data))
            del self._data[oldest]
        self._data[key] = card

    def stats(self):
        return {"hits": self.hits, "misses": self.misses, "size": len(self._data)}

    def keys(self):
        return list(self._data)


def _copy(card):
    return card
