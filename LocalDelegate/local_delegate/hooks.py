"""Install Cline's native pre/post tool adapters without replacing other hooks."""

import json
import os
import shlex
import sys
from pathlib import Path

from . import settings
from .install import LAUNCHER


def script():
    args = [
        sys.executable,
        "-I",
        "-B",
        str(LAUNCHER),
        "--home",
        str(settings.HOME),
        "hook",
    ]
    if os.name == "nt":
        cmd = " ".join("'" + arg.replace("'", "''") + "'" for arg in args)
        return (
            "$OutputEncoding = [Console]::InputEncoding = [System.Text.UTF8Encoding]::new($false)\n"
            "$inputJson = [Console]::In.ReadToEnd()\n"
            "$inputJson | & " + cmd + "\n"
        ).encode("utf8")
    return ("#!/bin/sh\nexec " + shlex.join(args) + "\n").encode()


def update(remove=False, folder=None):
    target = folder or Path.home() / "Documents/Cline/Hooks"
    paths = [
        target / (name + (".ps1" if os.name == "nt" else ""))
        for name in ("PreToolUse", "PostToolUse")
    ]
    data = script()
    for p in paths:
        if p.exists() and p.read_bytes() != data:
            raise ValueError(f"Existing hook preserved: {p}")
    if remove:
        for p in paths:
            p.unlink(missing_ok=True)
        return
    target.mkdir(parents=True, exist_ok=True)
    for p in paths:
        if not p.exists():
            with p.open("xb") as f:
                f.write(data)
            if os.name != "nt":
                p.chmod(0o700)


def run():
    try:
        from .supervisor import hook

        result = hook(json.loads(sys.stdin.buffer.read()))
    except Exception as exc:
        result = {
            "cancel": False,
            "contextModification": "Local Delegate monitor unavailable ("
            + type(exc).__name__
            + "). Pause supervised work for Plan review.",
        }
    print(json.dumps(result))
