"""Cline Plan -> Act handoff, monitored at tool boundaries."""

import contextlib
import hashlib
import json
import re
import secrets
import sqlite3
import time

from . import engine, settings


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


@contextlib.contextmanager
def database():
    settings.HOME.mkdir(parents=True, exist_ok=True)
    with (
        contextlib.closing(
            sqlite3.connect(settings.HOME / "supervision.sqlite", timeout=3)
        ) as db,
        db,
    ):
        db.execute(
            "CREATE TABLE IF NOT EXISTS plans(id TEXT PRIMARY KEY, task TEXT, state TEXT, updated REAL)"
        )
        db.execute("BEGIN IMMEDIATE")
        yield db


def store(db, s, task=None):
    db.execute(
        "INSERT INTO plans VALUES(?,?,?,?) ON CONFLICT(id) DO UPDATE SET state=excluded.state,updated=excluded.updated",
        (s["id"], task, json.dumps(s), time.time()),
    )


def fetch(db, run):
    row = db.execute("SELECT state FROM plans WHERE id=?", (run,)).fetchone()
    if not row:
        raise ValueError("Unknown plan ID")
    return json.loads(row[0])


def plan(aim, design, requirements, steps, checks, kind="implementation"):
    cfg = engine.CONFIG
    if kind not in engine.KINDS:
        raise ValueError("Unknown milestone category")
    if not cfg["enabled"] or kind not in cfg["categories"]:
        return {"action": "review", "reason": "disabled_by_settings"}
    for entries in ([aim, design], requirements, steps, checks):
        if (
            not isinstance(entries, list)
            or not 1 <= len(entries) <= 20
            or not all(
                isinstance(t, str) and t.strip() and len(t) <= 2000 for t in entries
            )
        ):
            raise ValueError(
                "Supply concise aim, design, requirements, steps and exact check commands"
            )
    if len(set(checks)) != len(checks):
        raise ValueError("Use distinct verification commands")
    if len(json.dumps([aim, design, requirements, steps, checks])) > 10000:
        raise ValueError("Split this plan into smaller milestones")
    info = engine.profile()
    reason = engine.choose(info, kind)
    if reason:
        return {"action": "review", "reason": reason}
    per_turn = engine.budget(info, aim + design, cfg["max_tokens"])
    limit = cfg["act_turns"]
    run = secrets.token_hex(12)
    state = dict(
        id=run,
        profile=info["profile"],
        model=info["model"],
        kind=kind,
        brief=dict(
            aim=aim,
            design=design,
            requirements=requirements,
            steps=steps,
            checks=checks,
        ),
        status="ready",
        reason=None,
        passed=[],
        turns=0,
        failures=0,
        history=[],
        active_s=0,
        stall_s=0,
        turn_s=per_turn,
        stall_limit=max(cfg["stall_s"], cfg["stall_turns"] * per_turn),
        time_limit=max(cfg["active_s"], cfg["active_turns"] * per_turn),
        turn_limit=limit,
        repeats=cfg["repeat_limit"],
        cycles=cfg["cycle_limit"],
        cycle_length=cfg["cycle_length"],
        last=None,
    )
    with database() as db:
        db.execute("DELETE FROM plans WHERE updated<?", (time.time() - 7 * 86400,))
        store(db, state)
    return dict(
        action="request_act",
        ld_proposal=run,
        plan_id=run,
        model=info["model"],
        turn_budget_s=per_turn,
        stall_s=state["stall_limit"],
        active_s=state["time_limit"],
        instructions="End the final plan with LD-PLAN followed by a space and the plan_id on its own line. Wait for native approval.",
    )


def begin(plan_id):
    with database() as db:
        s = fetch(db, plan_id)
        if (
            s["status"] != "ready"
            or not engine.CONFIG["enabled"]
            or s["profile"] != engine.identity()
        ):
            raise ValueError("Check the current model and prepare a fresh plan")
        return {
            "ld_act_id": s["id"],
            "brief": s["brief"],
            "action": "wait_for_hook",
            "instructions": "Proceed only with the Local Delegate monitoring active confirmation. Use normal Cline tools and approvals.",
        }


def review(plan_id):
    with database() as db:
        s = fetch(db, plan_id)
    result = {k: v for k, v in s.items() if k not in ("history", "last", "profile")}
    result["outstanding"] = [c for c in s["brief"]["checks"] if c not in s["passed"]]
    return result


def stop(s, reason):
    s.update(status="review", reason=reason)
    if s.get("automatic"):
        return {
            "cancel": True,
            "errorMessage": f"Local Delegate review requested ({reason}). Plan {s['id']}.",
        }
    return {
        "cancel": True,
        "errorMessage": f"Local Delegate paused Act ({reason}). Switch to Plan for frontier review. Call act_review with plan_id {s['id']}. Checks observed {len(s['passed'])}/{len(s['brief']['checks'])}.",
    }


def tick(s, now):
    # Time between a previous tool result and the next proposal. Cap long idle gaps.
    if s["last"] is not None:
        elapsed = min(s["turn_s"], max(0, now - s["last"]))
        s["active_s"] += elapsed
        s["stall_s"] += elapsed
        s["last"] = None
    if s["active_s"] >= s["time_limit"]:
        return stop(s, "active time budget reached")
    if s["stall_s"] >= s["stall_limit"]:
        return stop(s, "no new passing checks")
    return tick_limits(s) if s["turns"] >= s["turn_limit"] else None


def observe(s, event, now):
    name = event.get("toolName", "")
    params = event.get("parameters") or {}
    result = str(event.get("result", ""))
    command = params.get("command", "")
    code = re.search(r"\[Command completed with exit code (-?\d+)\]\s*$", result)
    failed = event.get("success") is False or bool(code and int(code[1]) != 0)
    s["turns"] += 1
    s["last"] = now
    checks = s["brief"]["checks"]
    if (
        name in ("execute_command", "run_command", "bash", "shell")
        and command in checks
    ):
        if failed and command in s["passed"]:
            s["passed"].remove(command)
        if (
            event.get("success") is True
            and code
            and not failed
            and command not in s["passed"]
        ):
            s["passed"].append(command)
            s.update(stall_s=0, failures=0, history=[])
            if len(s["passed"]) == len(checks):
                return stop(s, "all planned commands passed; verify requirements")
            return {
                "contextModification": f"New check passed. {len(s['passed'])}/{len(checks)} observed. Continue the approved plan."
            }
    if (
        name
        in (
            "write_to_file",
            "replace_in_file",
            "apply_patch",
            "edit_file",
            "write_file",
            "edit",
            "write",
        )
        and not failed
    ):
        s["passed"] = []
    if failed:
        s["failures"] += 1
    fingerprint = digest(
        json.dumps(
            [name, params, re.sub(r"\b\d+(\.\d+)?(ms|s)\b", "<time>", result)],
            sort_keys=True,
        )
    )
    n = s.get("cycles", s["repeats"])
    length = s.get("cycle_length", 3)
    history = s["history"] = (s["history"] + [fingerprint])[-length * n :]
    if s["failures"] >= s["repeats"]:
        return stop(s, "repeated tool failures")
    for size in range(1, length + 1):
        if len(history) >= size * n and history[-size * n :] == history[-size:] * n:
            return stop(s, "repeated tool cycle")
    return tick_limits(s)


def tick_limits(s):
    if s["turns"] >= s["turn_limit"]:
        return stop(s, "tool budget reached")
    return {"cancel": False}


def hook(payload):
    noop = {"cancel": False}
    task = payload.get("taskId")
    pre = payload.get("preToolUse")
    post = payload.get("postToolUse")
    event = post or pre
    if (
        not task
        or not event
        or not engine.CONFIG["enabled"]
        or not (settings.HOME / "supervision.sqlite").exists()
    ):
        return noop
    key = digest(task)
    now = time.time()
    name = event.get("toolName", "")
    with database() as db:
        if (
            post
            and post.get("success") is True
            and ("act_plan" in name or "mcp" in name.lower())
        ):
            from .bridge import reserve

            reserved = reserve(db, key, post.get("result", ""))
            if reserved:
                return reserved
        if (
            post
            and post.get("success") is True
            and ("act_begin" in name or "mcp" in name.lower())
        ):
            raw = str(post.get("result", "")).replace(chr(92), "")
            match = re.search(r'"ld_act_id"\s*:\s*"([0-9a-f]{24})"', raw)
            if match:
                s = fetch(db, match[1])
                if s["status"] != "ready" or s["profile"] != engine.identity():
                    return {
                        "cancel": True,
                        "errorMessage": "Stale plan. Return to Plan.",
                    }
                db.execute("UPDATE plans SET task=NULL WHERE task=?", (key,))
                db.execute("UPDATE plans SET task=? WHERE id=?", (key, s["id"]))
                s.update(status="active", last=now)
                store(db, s)
                return {
                    "contextModification": "Local Delegate monitoring active. Follow the brief and run each approved check exactly. Stop at review."
                }
        row = db.execute(
            "SELECT state FROM plans WHERE task=? AND updated>?",
            (
                key,
                now - 86400,
            ),
        ).fetchone()
        if not row:
            return noop
        s = json.loads(row[0])
        if s["status"] != "active":
            # Leave Plan inspection and subsequent handoffs available.
            if (
                pre
                and s["status"] == "review"
                and name
                in (
                    "write_to_file",
                    "replace_in_file",
                    "apply_patch",
                    "edit_file",
                    "write_file",
                    "edit",
                    "write",
                    "execute_command",
                    "run_command",
                    "bash",
                    "shell",
                )
            ):
                return {
                    "cancel": True,
                    "errorMessage": f"Return to Plan and review {s['id']} before another Act milestone.",
                }
            return noop
        if pre:
            if name in ("ask_followup_question", "ask_user_question"):
                s["last"] = None
                store(db, s)
                return noop
            answer = tick(s, now)
            if name == "attempt_completion":
                answer = stop(
                    s, "worker requested completion; verify outstanding checks"
                )
            if not answer and engine.identity() != s["profile"]:
                answer = stop(s, "selected model changed")
        else:
            answer = observe(s, post, now)
        store(db, s)
        return answer or noop
