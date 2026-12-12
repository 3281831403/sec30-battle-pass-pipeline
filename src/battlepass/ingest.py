"""Intake for experience rows.

One row is one pipe separated line::

    stamp|player|season|xp|source

The stamp is a ten digit epoch reading, the player a handle such as
``bp-10234``, the season a two digit tag, the experience a positive amount up
to five hundred and the source one of the four documented taps.

A row is taken whole or refused under the code of the first rule it broke.  The
experience is credited when the row is folded, not when it is read, so the
intake keeps the face value and the booster rule lives in one place.
"""

from __future__ import annotations

import re
import sys

from . import SOURCES, Tally

STAMP_LO = 1600000000
STAMP_HI = 1900000000
XP_MIN = 10
XP_MAX = 500

_PLAYER = re.compile(r"bp-[0-9]{5}\Z")
_SEASON = re.compile(r"s-[0-9]{2}\Z")


def credit(source, xp):
    """Experience actually credited for a row."""
    return xp * 2 if source == "booster" else xp


def read(lines, tally=None):
    """Turn raw lines into accepted records; returns ``(records, reasons)``."""
    tally = tally if tally is not None else Tally()
    records = []
    reasons = {}
    for line in lines:
        tally.add(1)
        record, code = judge(line)
        if record is None:
            reasons[code] = reasons.get(code, 0) + 1
            continue
        tally.add(1)
        record["id"] = len(records)
        records.append(record)
    return records, reasons


def judge(line):
    """Read one line; ``(record, "")`` or ``(None, code)``."""
    if not isinstance(line, str):
        return None, "bad_fields"
    parts = line.strip().split("|")
    if len(parts) != 5:
        return None, "bad_fields"
    stamp_text, player, season, xp_text, source = [p.strip() for p in parts]
    if len(stamp_text) != 10 or not stamp_text.isdigit():
        return None, "bad_stamp"
    stamp = int(stamp_text)
    if not STAMP_LO <= stamp <= STAMP_HI:
        return None, "bad_stamp"
    if not _PLAYER.match(player):
        return None, "bad_player"
    if not _SEASON.match(season):
        return None, "bad_season"
    if not xp_text.isdigit():
        return None, "bad_xp"
    xp = int(xp_text)
    if not XP_MIN <= xp <= XP_MAX:
        return None, "bad_xp"
    if source not in SOURCES:
        return None, "bad_source"
    return {
        "stamp": stamp,
        "player": sys.intern(player),
        "season": sys.intern(season),
        "xp": xp,
        "source": sys.intern(source),
    }, ""
