"""User state lives outside the source distribution."""

import json
import os
import tempfile
from pathlib import Path

HOME = (
    Path(os.environ.get("LOCAL_DELEGATE_HOME", "~/.local-delegate"))
    .expanduser()
    .resolve()
)
CONFIG = HOME / "settings.json"
DEFAULTS = dict(
    enabled=True,
    model="",
    endpoint="",
    context=8192,
    auto_switch=True,
    max_handbacks=3,
    act_turns=25,
    stall_s=180,
    active_s=600,
    repeat_limit=3,
    max_tokens=1536,
    deadline_s=245,
    startup_s=40,
    min_trials=3,
    min_success=0.5,
    cooldown_hours=24,
    budget_scale=2.0,
    history_window=20,
    interview_min=2,
    cycle_limit=3,
    cycle_length=3,
    min_budget_s=30,
    overhead_s=12,
    stall_turns=2,
    active_turns=4,
    input_bytes=5600,
    evaluation_tokens=160,
    categories=["implementation", "debugging", "tests", "review", "transform"],
)
BOUNDS = dict(
    max_handbacks=(0, 20),
    act_turns=(2, 500),
    stall_s=(10, 86400),
    active_s=(30, 86400),
    repeat_limit=(2, 10),
    context=(2048, 262144),
    max_tokens=(64, 8192),
    deadline_s=(5, 3600),
    startup_s=(5, 600),
    min_trials=(1, 200),
    history_window=(1, 200),
    interview_min=(0, 4),
    cycle_limit=(2, 10),
    cycle_length=(1, 10),
    min_budget_s=(1, 3600),
    overhead_s=(0, 600),
    stall_turns=(0, 30),
    active_turns=(0, 60),
    input_bytes=(64, 32768),
    evaluation_tokens=(64, 1024),
    min_success=(0, 1),
    cooldown_hours=(0, 8760),
    budget_scale=(0.1, 10),
)


def validate(data):
    if not isinstance(data, dict) or set(data) - DEFAULTS.keys():
        raise ValueError("Unknown settings or invalid JSON object")
    s = {**DEFAULTS, **data}
    for key, default in DEFAULTS.items():
        value = s[key]
        if type(value) != type(default) and not (
            type(default) is float and type(value) is int
        ):
            raise ValueError(f"Wrong type for {key}")
        if key in BOUNDS and not BOUNDS[key][0] <= value <= BOUNDS[key][1]:
            raise ValueError(f"Out of range: {key}")
    if s["min_trials"] > s["history_window"]:
        raise ValueError("Minimum verified trials cannot exceed history window")
    if s["max_tokens"] >= s["context"]:
        raise ValueError("max_tokens must be less than context")
    if any(k not in DEFAULTS["categories"] for k in s["categories"]):
        raise ValueError("Unknown task category")
    if s["endpoint"]:
        s["endpoint"] = endpoint_url(s["endpoint"])
    for path in [s["model"]]:
        if not isinstance(path, str) or (
            path and not Path(path).expanduser().is_absolute()
        ):
            raise ValueError("Use absolute paths or ~/ paths")
    return s


def load():
    data = json.loads(CONFIG.read_bytes()) if CONFIG.exists() else {}
    if isinstance(data, dict):
        if "repeat_limit" in data:
            data.setdefault("cycle_limit", data["repeat_limit"])
        for old in ("model_dirs", "default_dirs", "ports", "server", "device", "gpu_layers", "act_port", "server_idle_min"):
            data.pop(old, None)
    return validate(data)


def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf8") as f:
            json.dump(data, f, indent=2)
            f.write("\n")
        os.replace(tmp, path)
    finally:
        Path(tmp).unlink(missing_ok=True)


def save(data):
    write(CONFIG, validate(data))


def endpoint_url(url):
    from urllib.parse import urlsplit

    url = (url or "").strip().rstrip("/")
    parsed = urlsplit(url)
    if (parsed.scheme not in ("http", "https") or not parsed.hostname
            or parsed.username is not None or parsed.query or parsed.fragment
            or parsed.port == 0 or any(c.isspace() for c in url) or chr(92) in url):
        raise ValueError("Configure a trusted llama.cpp Base URL in Act mode, including /v1.")
    return url
