"""Application commands. Run from source with python delegate.py."""

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path


def show(data):
    print(json.dumps(data, indent=2))


def main():
    app = argparse.ArgumentParser(description="Local Delegate — calibrate and delegate")
    app.add_argument("--home", help="Separate private settings and history directory")
    sub = app.add_subparsers(dest="action", required=True)
    for name in [
        "setup",
        "profile",
        "interview",
        "serve",
        "hook",
        "native-event",
        "ide-settings",
        "install-hooks",
        "remove-hooks",
        "settings",
    ]:
        sub.add_parser(name)
    set_cmd = sub.add_parser(
        "set", help="Set a field using a string, number, boolean or JSON list"
    )
    set_cmd.add_argument("key")
    set_cmd.add_argument("value")
    task = sub.add_parser("run", help="Request a local candidate without Cline")
    task.add_argument("kind")
    task.add_argument("task")
    for name in ["install-cline", "remove-cline"]:
        cmd = sub.add_parser(name)
        cmd.add_argument("--settings-file", type=Path)
        cmd.add_argument("--rule-file", type=Path)
        if name == "install-cline":
            cmd.add_argument("--tools-only", action="store_true")
            cmd.add_argument("--replace-pilot", action="store_true")
    args = app.parse_args()
    if args.home:
        os.environ["LOCAL_DELEGATE_HOME"] = args.home
    from . import install, settings

    try:
        action = args.action
        if action == "ide-settings":
            from . import ide

            ide.main()
            return
        if action == "native-event":
            from . import bridge

            bridge.main()
            return
        if action in ("hook", "install-hooks", "remove-hooks"):
            from . import hooks

            if action == "hook":
                hooks.run()
            else:
                hooks.update(action == "remove-hooks")
            return
        if action in ("install-cline", "remove-cline"):
            install.update(
                action == "remove-cline",
                getattr(args, "replace_pilot", False),
                not getattr(args, "tools_only", False),
                args.settings_file or install.TARGET,
                args.rule_file or install.RULE,
            )
            return
        cfg = settings.load()
        if action == "settings":
            print(settings.CONFIG, file=sys.stderr)
            show(cfg)
        elif action == "set":
            if args.key not in settings.DEFAULTS:
                raise ValueError("Unknown key. See settings for valid fields")
            value = args.value
            if not isinstance(settings.DEFAULTS[args.key], str):
                value = json.loads(value)
            cfg[args.key] = value
            settings.save(cfg)
            print("Saved", args.key, "in", settings.CONFIG)
        elif action == "setup":
            cfg["endpoint"] = settings.endpoint_url(
                input(f"Act Base URL [{cfg['endpoint']}]: ").strip() or cfg["endpoint"])
            cfg["model"] = input(f"GGUF model path [{cfg['model']}]: ").strip().strip('"') or cfg["model"]
            if not cfg["model"]:
                raise ValueError("Choose a model first.")
            settings.save(cfg)
            print("Saved", settings.CONFIG)
        else:
            from . import engine

            if action == "serve":
                from .cline import serve

                serve()
            elif action == "run":
                show(engine.delegate(args.kind, args.task))
            elif action == "interview":
                show(engine.interview())
            elif action == "profile":
                show(engine.profile())
    except (
        ValueError,
        OSError,
        RuntimeError,
        EOFError,
        subprocess.SubprocessError,
    ) as e:
        app.exit(1, f"Local Delegate: {e}\n")


if __name__ == "__main__":
    main()
