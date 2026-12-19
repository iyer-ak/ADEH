"""Local execution and verification policy. No generated code is executed."""

import ast
import contextlib
import hashlib
import json
import math
import os
import platform
import http.client
import urllib.error
import sqlite3
import statistics
import time
import urllib.request
import uuid
from pathlib import Path

from . import settings


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


DB = settings.HOME / "history.sqlite"


def configure(values=None, api_key=""):
    global CONFIG, MODEL, API_KEY
    CONFIG = settings.load() if values is None else settings.validate(values)
    MODEL = Path(CONFIG["model"]).expanduser()
    API_KEY = api_key or ""


configure()
KINDS = ["implementation", "debugging", "tests", "review", "transform"]
PROBES = [
    (
        "Return only a JSON array of the distinct numbers in [4,1,4,9,0,1] in first-seen order.",
        [4, 1, 9, 0],
    ),
    (
        "Python bug fix: def clamp(x, lo, hi): return min(lo, max(x, hi)). Reply only with a JSON array of corrected function outputs for (3,1,5),(-1,1,5),(7,1,5).",
        [3, 1, 5],
    ),
    (
        'Return only a JSON array of all strings in ["AA","x","y","yy","aa","Z"] with length 2, lowercased, preserving duplicates and order.',
        ["aa", "yy", "aa"],
    ),
    (
        "Fix this Python function for positive integers. Return ONLY the complete corrected function, no tests or explanation.\ndef ceil_div(n, d):\n    return n // d",
        None,
    ),
]


def identity():
    if not CONFIG["model"] or not CONFIG["endpoint"]:
        raise ValueError("Configure the selected model and Act endpoint first.")
    key = (os.environ.get("COMPUTERNAME") or platform.node(),
           CONFIG["endpoint"], CONFIG["model"])
    return hashlib.sha256(repr(key).encode()).hexdigest()[:16]


def connect():
    DB.parent.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(DB, timeout=5)
    db.execute("""CREATE TABLE IF NOT EXISTS runs (
    id TEXT PRIMARY KEY, profile TEXT, kind TEXT, state TEXT, pp REAL, gen REAL,
    tokens INTEGER, seconds REAL, created INTEGER)""")
    return db


def record(kind, state, timing, seconds):
    run = uuid.uuid4().hex
    with contextlib.closing(connect()) as db, db:
        db.execute(
            "INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?)",
            (
                run,
                identity(),
                kind,
                state,
                timing.get("prompt_per_second"),
                timing.get("predicted_per_second"),
                timing.get("predicted_n"),
                round(seconds, 2),
                int(time.time()),
            ),
        )
    return run


def profile():
    with contextlib.closing(connect()) as db:
        rows = db.execute(
            "SELECT kind,state,pp,gen,tokens,created FROM runs WHERE profile=? ORDER BY rowid DESC",
            (identity(),),
        ).fetchall()

    def samples(i):
        samples = [r[i] for r in rows if r[i] and r[i] > 0 and math.isfinite(r[i])][
            : CONFIG["history_window"]
        ]
        return samples

    def rate(i):
        values = samples(i)
        return max(0.01, round(statistics.median(values), 2)) if values else None

    stats = {}
    for kind in KINDS:
        states = [r[1] for r in rows if r[0] == kind and r[1] in ("pass", "fail")][
            : CONFIG["history_window"]
        ]
        last = max(
            (r[5] for r in rows if r[0] == kind and r[1] in ("pass", "fail")), default=0
        )
        recent = time.time() - last < CONFIG["cooldown_hours"] * 3600
        stats[kind] = {
            "verified": len(states),
            "passed": states.count("pass"),
            "route": "lead"
            if recent
            and len(states) >= CONFIG["min_trials"]
            and (states.count("pass") + 1) / (len(states) + 2) < CONFIG["min_success"]
            else "local_trial",
        }
    return dict(
        model=MODEL.name,
        profile=identity(),
        prompt_tps=rate(2),
        decode_tps=rate(3),
        speed_samples=len(samples(3)),
        evaluated_at=next((r[5] for r in rows if r[0] == "probe"), None),
        interview=[r[1] for r in rows if r[0] == "probe"][:4][::-1],
        tasks=stats,
    )


def budget(info, text, limit):
    # Separate prefill and decoding. The hard cap is a service deadline, never a capability label.
    if not info["prompt_tps"] or not info["decode_tps"]:
        return CONFIG["deadline_s"]
    estimate = (
        len(text.encode()) / 2.5 / info["prompt_tps"] + limit / info["decode_tps"]
    )
    return min(
        CONFIG["deadline_s"],
        max(
            CONFIG["min_budget_s"],
            math.ceil(CONFIG["overhead_s"] + CONFIG["budget_scale"] * estimate),
        ),
    )


@contextlib.contextmanager
def worker():
    # A process-scoped lock protects shared VRAM across Cline IDE sessions.
    DB.parent.mkdir(parents=True, exist_ok=True)
    with (DB.parent / "vram.lock").open("a+b") as lock:
        lock.seek(0)
        if os.name == "nt":
            import msvcrt

            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield connect_endpoint()


def connect_endpoint():
    base = settings.endpoint_url(CONFIG["endpoint"])
    client = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    headers = {"Content-Type": "application/json"}
    if API_KEY:
        headers["Authorization"] = "Bearer " + API_KEY

    def request(path, data=None, timeout=None):
        url = base + "/" + path
        if path == "props" and base.endswith("/v1"):
            url = base[:-3] + "/props"
        try:
            req = urllib.request.Request(url, data, headers)
            with client.open(req, timeout=timeout or CONFIG["startup_s"]) as response:
                result = json.load(response)
            if not isinstance(result, dict) or result.get("error"):
                raise RuntimeError(f"Server error at {url}. Check the llama.cpp logs.")
            return result
        except urllib.error.HTTPError as exc:
            hint = {401: "Check the API key.", 403: "Check access permissions.",
                    404: "Check the Act Base URL and llama.cpp route.",
                    503: "The model may still be loading."}.get(exc.code, "Check the llama.cpp logs.")
            raise RuntimeError(f"HTTP {exc.code} from {url}. {hint}") from exc
        except (OSError, http.client.HTTPException) as exc:
            if isinstance(getattr(exc, "reason", exc), TimeoutError):
                raise TimeoutError(f"Request timed out at {url}. Check server load and time limits.") from exc
            raise RuntimeError(f"Cannot reach {url}. Check the Act URL and running llama.cpp server.") from exc
        except ValueError as exc:
            raise RuntimeError(f"Invalid server response at {url}. Check the Act Base URL.") from exc

    start = time.perf_counter()
    props = request("props")
    loaded = props.get("model_path")
    if not isinstance(loaded, str) or not loaded or Path(loaded) != MODEL:
        raise RuntimeError(f"Cannot verify the selected Act model at {base}. Check the loaded GGUF and /props.")
    return request, round((time.perf_counter() - start), 4)


def generate(request, prompt, limit, seconds):
    payload = dict(
        model=CONFIG["model"],
        messages=[dict(role="user", content=prompt)],
        max_tokens=limit,
        temperature=0,
        chat_template_kwargs={"enable_thinking": False},
    )
    start = time.monotonic()
    result = request("chat/completions", json.dumps(payload).encode(), seconds)
    try:
        choice = result["choices"][0]
        content = choice["message"]["content"].strip()
        end = choice["finish_reason"]
        timing = result["timings"]
        if (not content or not end or not isinstance(timing, dict)
                or not all(type(timing.get(k)) in (int, float) and math.isfinite(timing[k])
                           and timing[k] >= 0 for k in ("predicted_n", "prompt_per_second", "predicted_per_second"))):
            raise ValueError
        if result.get("model") and result["model"] not in (CONFIG["model"], MODEL.name):
            raise RuntimeError(f"Unexpected model in response from {CONFIG['endpoint']}.")
    except (KeyError, IndexError, TypeError, AttributeError, ValueError) as exc:
        raise RuntimeError(f"Invalid completion or missing llama.cpp timings at {CONFIG['endpoint']}.") from exc
    return content, end, timing, time.monotonic() - start


def unfence(text):
    lines = text.strip().splitlines()
    if len(lines) > 2 and lines[0].startswith("```") and lines[-1].strip() == "```":
        return "\n".join(lines[1:-1])
    return text


def check_probe(text, expected):
    try:
        clean = unfence(text)
        if expected is not None:
            return json.dumps(json.loads(clean)) == json.dumps(expected)
        # Interpret only a bounded arithmetic expression. Never eval or import candidate code.
        tree = ast.parse(clean)
        (fn,) = tree.body
        if (
            not isinstance(fn, ast.FunctionDef)
            or fn.name != "ceil_div"
            or [x.arg for x in fn.args.args] != ["n", "d"]
        ):
            return False
        (statement,) = fn.body
        if not isinstance(statement, ast.Return) or len(list(ast.walk(tree))) > 50:
            return False

        def value(x, n, d):
            if isinstance(x, ast.Name):
                return {"n": n, "d": d}[x.id]
            if (
                isinstance(x, ast.Constant)
                and type(x.value) == int
                and abs(x.value) < 100
            ):
                return x.value
            if isinstance(x, ast.UnaryOp) and isinstance(x.op, ast.USub):
                return -value(x.operand, n, d)
            if isinstance(x, ast.BinOp):
                a, b = value(x.left, n, d), value(x.right, n, d)
                if isinstance(x.op, ast.Add):
                    return a + b
                if isinstance(x.op, ast.Sub):
                    return a - b
                if isinstance(x.op, ast.FloorDiv):
                    return a // b
            raise ValueError()

        return all(
            value(statement.value, n, d) == (n + d - 1) // d
            for n in range(1, 26)
            for d in range(1, 10)
        )
    except Exception:
        return False


def interview(progress=None):
    """Grade only complete evaluations. Partial runs cannot replace a prior score."""
    key = identity()
    rows = []
    with worker() as (request, load):
        for index, (prompt, expected) in enumerate(PROBES, 1):
            if progress:
                progress(index, len(PROBES))
            text, end, timing, elapsed = generate(
                request,
                prompt,
                CONFIG["evaluation_tokens"],
                budget(profile(), prompt, CONFIG["evaluation_tokens"]),
            )
            if end != "stop":
                raise RuntimeError("Incomplete response. Previous evaluation retained.")
            state = "pass" if check_probe(text, expected) else "fail"
            rows.append(
                (
                    uuid.uuid4().hex,
                    key,
                    "probe",
                    state,
                    timing.get("prompt_per_second"),
                    timing.get("predicted_per_second"),
                    timing.get("predicted_n"),
                    round(elapsed, 2),
                    int(time.time()),
                )
            )
        if identity() != key:
            raise RuntimeError("Selection changed during evaluation")
        with contextlib.closing(connect()) as db, db:
            db.executemany("INSERT INTO runs VALUES(?,?,?,?,?,?,?,?,?)", rows)
        result = profile()
        result["connection_s"] = load
        for label, i in (("evaluation_prompt_tps", 4), ("evaluation_decode_tps", 5)):
            rates = [r[i] for r in rows if r[i] and r[i] > 0 and math.isfinite(r[i])]
            result[label] = round(statistics.median(rates), 2) if rates else None
        return result


def choose(info, kind):
    if info["tasks"][kind]["route"] == "lead":
        return "recent_verified_failures"
    if (
        len(info["interview"]) == 4
        and info["interview"].count("pass") < CONFIG["interview_min"]
    ):
        return "weak_interview"
    return None


def delegate(kind, task, format="text", max_tokens=512):
    if (
        kind not in KINDS
        or format not in ("text", "json", "python")
        or type(max_tokens) != int
        or not 64 <= max_tokens <= 8192
    ):
        raise ValueError("invalid options")
    if not CONFIG["enabled"] or kind not in CONFIG["categories"]:
        return dict(action="escalate", reason="disabled_by_settings")
    max_tokens = min(max_tokens, CONFIG["max_tokens"])
    if (
        not isinstance(task, str)
        or not task.strip()
        or len(task.encode()) > CONFIG["input_bytes"]
    ):
        return dict(action="escalate", reason="empty_or_oversized_task")
    try:
        info = profile()
    except (ValueError, OSError) as exc:
        return dict(action="escalate", reason="configuration_error", error=str(exc))
    reason = choose(info, kind)
    if reason:
        return dict(action="escalate", reason=reason)
    prompt = (
        "Solve this bounded coding subtask. Return only the requested artifact ("
        + format
        + "). No tools or file access.\n"
        + task
    )
    if len(prompt.encode()) + max_tokens + 128 > CONFIG["context"]:
        return dict(action="escalate", reason="context_limit")
    seconds = budget(info, prompt, max_tokens)
    start = time.monotonic()
    try:
        with worker() as (request, load):
            text, end, timing, elapsed = generate(request, prompt, max_tokens, seconds)
    except Exception as e:
        reason = "timeout" if isinstance(e, TimeoutError) else "runtime_unavailable"
        record(kind, reason, {}, time.monotonic() - start)
        return dict(
            action="escalate",
            reason=reason,
            error_type=type(e).__name__,
            error=str(e) if isinstance(e, (RuntimeError, TimeoutError)) else "Endpoint unavailable or busy.",
            budget_s=seconds,
        )
    text = unfence(text) if format != "text" else text
    state = "pending"
    if end != "stop":
        state = "incomplete"
    elif not text.strip():
        state = "fail"
    else:
        try:
            if format == "python":
                compile(text, "candidate", "exec")
            if format == "json":
                json.loads(text)
        except (SyntaxError, ValueError, RecursionError):
            state = "fail"
    run = record(kind, state, timing, elapsed)
    result = dict(
        id=run,
        budget_s=seconds,
        connection_s=load,
        elapsed_s=round(elapsed, 2),
        tokens=timing["predicted_n"],
    )
    if state != "pending":
        return dict(result, action="escalate", reason=state)
    return dict(result, action="verify", candidate=text)


def outcome(id, passed):
    if type(passed) != bool:
        raise ValueError("expected boolean")
    with contextlib.closing(connect()) as db, db:
        cur = db.execute(
            "UPDATE runs SET state=? WHERE id=? AND profile=? AND state='pending'",
            ("pass" if passed else "fail", id, identity()),
        )
        if cur.rowcount != 1:
            raise ValueError("unknown or already graded trial")
    return {"action": "accept" if passed else "escalate"}
