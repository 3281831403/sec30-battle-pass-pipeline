"""Intake for experience rows.

One row is one pipe separated line::

    stamp|player|season|xp|source

The stamp is a ten digit epoch reading, the player a handle such as
``bp-10234``, the season a two digit tag, the experience a positive amount up
to five hundred and the source one of the four documented taps.

A row is taken whole or refused under the code of the first rule it broke.  A
refused line is returned exactly as it arrived (never re-encoded or trimmed in
the ledger), together with its refusal code.  The experience is credited when
the row is folded, not when it is read, so the intake keeps the face value and
the booster rule lives in one place.
"""

from __future__ import annotations

import re

from . import SOURCES, Tally

STAMP_LO = 1600000000
STAMP_HI = 1900000000
XP_MIN = 10
XP_MAX = 500

_PLAYER = re.compile(r"bp-[0-9]{5}\Z")
_SEASON = re.compile(r"s-[0-9]{2}\Z")

# Refusal codes, in the order the rules are applied.
CODE_FIELDS = "bad_fields"
CODE_STAMP = "bad_stamp"
CODE_PLAYER = "bad_player"
CODE_SEASON = "bad_season"
CODE_XP = "bad_xp"
CODE_SOURCE = "bad_source"


def credit(source, xp):
    """Experience actually credited for a row: boosters count double."""
    return xp * 2 if source == "booster" else xp


def read(lines, tally=None):
    """Turn raw lines into accepted records.

    Returns ``(records, reasons)`` where ``reasons`` maps each refusal code
    to the number of rows refused under it.  The original refused lines are
    kept by :func:`read_ex` and wired into the run state by the pipeline.
    """
    records, reasons, _rejected = read_ex(lines, tally)
    return records, reasons


def read_ex(lines, tally=None):
    """Like :func:`read`, but also returns ``(raw_line, code)`` for every
    refused row, in arrival order, with the line untouched."""
    tally = tally if tally is not None else Tally()
    records = []
    reasons = {}
    rejected = []
    for raw in lines:
        tally.add(1)
        record, code = judge(raw)
        if record is None:
            reasons[code] = reasons.get(code, 0) + 1
            rejected.append((raw, code))
            continue
        tally.add(1)
        record["id"] = len(records)
        records.append(record)
    return records, reasons, rejected


def judge(line):
    """Read one line; return ``(record, "")`` or ``(None, code)``.

    The first broken rule in validation order owns the refusal code, matching
    the independent reading used as ground truth.
    """
    if not isinstance(line, str):
        return None, CODE_FIELDS
    parts = line.strip().split("|")
    if len(parts) != 5:
        return None, CODE_FIELDS
    stamp_text, player, season, xp_text, source = [p.strip() for p in parts]
    if len(stamp_text) != 10 or not stamp_text.isdigit():
        return None, CODE_STAMP
    stamp = int(stamp_text)
    if not STAMP_LO <= stamp <= STAMP_HI:
        return None, CODE_STAMP
    if not isinstance(player, str) or not _PLAYER.match(player):
        return None, CODE_PLAYER
    if not isinstance(season, str) or not _SEASON.match(season):
        return None, CODE_SEASON
    if not xp_text.isdigit():
        return None, CODE_XP
    xp = int(xp_text)
    if not XP_MIN <= xp <= XP_MAX:
        return None, CODE_XP
    if source not in SOURCES:
        return None, CODE_SOURCE
    return {
        "stamp": stamp,
        "player": player,
        "season": season,
        "xp": xp,
        "source": source,
    }, ""
