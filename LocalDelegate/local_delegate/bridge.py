"""Task-scoped transitions for the optional JetBrains adapter. No provider keys."""

import json
import re
import sys
import time

from . import engine
from . import supervisor as sv


def reserve(db, task, output):
    """Only a result observed in this task can be approved by its native transition."""
    match = re.search(
        r'"ld_proposal"\s*:\s*"([0-9a-f]{24})"', str(output).replace("\\", "")
    )
    if not match:
        return None
    s = sv.fetch(db, match[1])
    if s["status"] != "ready" or s.get("owner", task) != task:
        return {"cancel": True, "errorMessage": "Stale Local Delegate proposal."}
    s["owner"] = task
    sv.store(db, s)
    return {
        "contextModification": f"End the plan with the exact line LD-PLAN {s['id']} for native approval."
    }


def transition(event):
    cfg = engine.CONFIG
    if not cfg["enabled"] or not cfg["auto_switch"]:
        return {}
    run = event["plan"]
    task = sv.digest(event["session"])
    op = event["op"]
    now = time.time()
    with sv.database() as db:
        s = sv.fetch(db, run)
        if (
            s.get("owner") != task
            or s["profile"] != engine.identity()
            or s["kind"] not in cfg["categories"]
        ):
            return {}
        if op == "approve":
            if s["status"] != "ready":
                return {}
            db.execute("UPDATE plans SET task=NULL WHERE task=?", (task,))
            db.execute("UPDATE plans SET task=? WHERE id=?", (task, run))
            s.update(handbacks=0, approved=now, automatic=True)
        else:
            if not s.get("automatic") or now - s["approved"] > 86400:
                return {}
            if not db.execute(
                "SELECT 1 FROM plans WHERE task=? AND id=?", (task, run)
            ).fetchone():
                return {}
            if op == "review":
                if s["status"] == "active" and event.get("timeout") is True:
                    sv.stop(s, "generation deadline reached")
                if s["status"] == "active" and event.get("completed") is True:
                    sv.stop(s, "worker ended its turn")
                if s["status"] != "review" or s.get("review_sent"):
                    return {}
                s["review_sent"] = True
                sv.store(db, s)
                left = max(0, cfg["max_handbacks"] - s["handbacks"])
                return dict(
                    mode="plan",
                    reason=s["reason"],
                    passed=len(s["passed"]),
                    total=len(s["brief"]["checks"]),
                    remaining=left,
                )
            if not s.get("review_sent") or s["status"] != "review":
                return {}
            if op == "finish" or (
                op == "return" and s["handbacks"] >= cfg["max_handbacks"]
            ):
                s.update(status="closed", automatic=False)
                sv.store(db, s)
                return {"closed": True}
            if op != "return":
                return {}
            s["handbacks"] += 1
        # Recheck every requirement after a repair. Never change the approved brief.
        s.update(
            status="active",
            reason=None,
            review_sent=False,
            passed=[],
            history=[],
            failures=0,
            turns=0,
            active_s=0,
            stall_s=0,
            last=now,
        )
        sv.store(db, s)
        return dict(mode="act", handbacks=s["handbacks"], turn_s=s["turn_s"])


def main():
    try:
        answer = transition(json.loads(sys.stdin.buffer.read()))
    except Exception:
        answer = {}
    print(json.dumps(answer))
