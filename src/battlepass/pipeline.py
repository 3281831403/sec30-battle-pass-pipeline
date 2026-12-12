"""End to end wiring for one season sweep.

``build`` turns a batch of raw lines into the state every later call works
against; ``progress`` answers one request; ``summarize`` and ``text`` expose the
run summary.  A refused request never reaches the card stage, so it cannot
move a counter, the tally or the cache.
"""

from __future__ import annotations

from . import Tally
from . import cache as cache_mod
from . import index as index_mod
from . import ingest as ingest_mod
from . import query as query_mod
from . import report as report_mod

DEFAULT_CAPACITY = 7


def build(lines, capacity=DEFAULT_CAPACITY, tally=None):
    """Build the state for a batch of raw lines.

    The optional tally meters intake work (reading and folding).  Query work
    is billed to the state's own fresh tally, so the intake and query cost
    calibers stay separate and a query round never inherits the ingestion
    bill.  The ``capacity`` is the hot-card resident slot count (0 keeps
    nothing).
    """
    intake_tally = tally if tally is not None else Tally()
    records, reasons, rejected = ingest_mod.read_ex(lines, intake_tally)
    index_obj = index_mod.assemble(records, intake_tally)
    rejected_count = sum(reasons.values())
    return {
        "capacity": int(capacity),
        "records": records,
        "rejected_lines": [raw for raw, _code in rejected],
        "rejections": [{"line": raw, "code": code} for raw, code in rejected],
        "index": index_obj,
        "cache": cache_mod.Keep(capacity),
        "tally": Tally(),
        "stats": {
            "seen": len(lines),
            "accepted": len(records),
            "rejected": rejected_count,
            "reject_reasons": reasons,
            "queries": 0,
            "rewards": 0,
        },
    }


def progress(state, spec):
    """Answer one request; ``{"ok": bool, "reason": str, "progress": ...}``.

    Malformed requests are refused before any state is touched: no query
    count, reward count, tally unit or cache entry moves.
    """
    ok, reason = query_mod.check(spec)
    if not ok:
        return {"ok": False, "reason": reason, "progress": None}
    card = query_mod.progress(state["index"], state["cache"], spec, state["tally"])
    state["stats"]["queries"] += 1
    state["stats"]["rewards"] += len(card["rewards"])
    return {"ok": True, "reason": "", "progress": card}


def summarize(state):
    """Return the run summary for a state."""
    return report_mod.build(state)


def text(state):
    """Return the rendered run summary for a state."""
    return report_mod.render(report_mod.build(state))
