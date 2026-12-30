"""Locate side effects committed after a cancellation acknowledgement."""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

__version__ = "0.1.0"


def num(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("expected finite number")
    return float(value)


def integer(value, lo, hi):
    if isinstance(value, bool) or not isinstance(value, int) or not lo <= value <= hi:
        raise ValueError(f"expected integer between {lo} and {hi}")
    return value


def rows(data, key):
    value = data[key]
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{key} must be a list of objects")
    return value


def report(ok, summary, details):
    return {"schema_version": 1, "ok": bool(ok), "summary": summary, "details": details}


def _object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate JSON key: {key}")
        result[key] = value
    return result


def _constant(value):
    raise ValueError(f"invalid JSON constant: {value}")


PROJECT = "CancelBoundaryLab"
TAGLINE = "Locate side effects committed after a cancellation acknowledgement."


def _ack_window(task, start, end, outcome, limit):
    """Sequence distance includes events from other tasks in this ordered stream."""
    gap = end - start
    reason = None
    if outcome == "finished":
        reason = "finish_without_ack"
    elif gap > limit:
        reason = "ack_deadline_missed"
    item = {"task": task, "request_seq": start, "observed_seq": end, "gap": gap, "outcome": outcome}
    return item, reason


def analyze(data, base_dir):
    deadline = integer(data["max_ack_gap"], 0, 10**12) if "max_ack_gap" in data else None
    pending = {}
    windows = []
    state = {}
    last = -1
    violations = []
    during = []
    late = []
    seen = set()
    count = 0
    allow = data.get("allow_inflight", False)
    if not isinstance(allow, bool):
        raise ValueError("invalid allow_inflight")
    for e in rows(data, "events"):
        s = integer(e["seq"], 0, 10**12)
        k = e["task"]
        kind = e["kind"]
        if (
            s <= last
            or not isinstance(k, str)
            or not k
            or kind not in ("start", "cancel_request", "cancel_ack", "effect", "finish")
        ):
            raise ValueError("invalid event")
        last = s
        count += 1
        cur = state.get(k)
        err = None
        if kind == "start":
            if cur is not None:
                err = "duplicate_start"
            else:
                state[k] = "running"
        elif cur is None:
            err = "missing_start"
        elif kind == "effect":
            eid = e["effect_id"]
            if not isinstance(eid, str) or not eid or (k, eid) in seen:
                raise ValueError("invalid effect ID")
            seen.add((k, eid))
            if cur == "requested":
                during.append({"task": k, "seq": s, "effect_id": eid})
            elif cur in ("acknowledged", "finished"):
                err = "effect_after_boundary"
                late.append({"task": k, "seq": s, "effect_id": eid, "boundary": cur})
        elif kind == "cancel_request":
            if cur != "running":
                err = "invalid_cancel_request"
            else:
                state[k] = "requested"
                if deadline is not None:
                    pending[k] = s
        elif kind == "cancel_ack":
            if cur != "requested":
                err = "ack_without_request"
            else:
                state[k] = "acknowledged"
        elif kind == "finish":
            if cur == "finished":
                err = "duplicate_finish"
            else:
                state[k] = "finished"
        if not err and k in pending and kind in ("finish", "cancel_ack"):
            item, err = _ack_window(k, pending.pop(k), s, state[k], deadline)
            windows.append(item)
        if err:
            violations.append({"task": k, "seq": s, "reason": err})
    if not count:
        raise ValueError("need events")
    inflight = sorted(k for k, v in state.items() if v in ("running", "requested"))
    for task, start in pending.items():
        item, reason = _ack_window(task, start, last, "pending", deadline)
        windows.append(item)
        if reason:
            violations.append({"task": task, "seq": last, "reason": reason})
    result = report(
        not violations and (allow or not inflight),
        {
            "events": count,
            "violations": len(violations),
            "during_cancel": len(during),
            "late_effects": len(late),
            "inflight": len(inflight),
        },
        {
            "violations": violations,
            "during_cancel": during,
            "late_effects": late,
            "inflight": inflight,
        },
    )

    if deadline is not None:
        result["details"]["ack_windows"] = windows
        result["summary"]["overdue_acks"] = sum(
            v["reason"] == "ack_deadline_missed" for v in violations
        )
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=TAGLINE)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("input", type=Path, help="UTF-8 JSON input")
    parser.add_argument("--json", action="store_true", help="machine-readable JSON")
    ns = parser.parse_args(argv)
    try:
        data = json.loads(
            ns.input.read_text(encoding="utf-8"),
            object_pairs_hook=_object,
            parse_constant=_constant,
        )
        if not isinstance(data, dict):
            raise ValueError("input must be JSON object")
        result = analyze(data, ns.input.parent)
        rendered = json.dumps(result, ensure_ascii=True, allow_nan=False, indent=2)
    except (ValueError, KeyError, TypeError, OverflowError, OSError, RecursionError) as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    if ns.json:
        print(rendered)
    else:
        print(f"{PROJECT}  |  {'PASS' if result['ok'] else 'REVIEW'}")
        for key, val in result["summary"].items():
            print(f"  {key:<26} {val}")
        print("  use --json for diagnostic details")
    return 0 if result["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
