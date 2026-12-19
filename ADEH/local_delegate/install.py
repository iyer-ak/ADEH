"""Install and undo only this adapter's Cline changes."""

import json
import sys
from pathlib import Path

from . import settings

NAME = "cline-local"
STATE = settings.HOME / "cline-install.json"
TARGET = Path.home() / ".cline/data/settings/cline_mcp_settings.json"
RULE = Path.home() / "Documents/Cline/Rules/local-delegation.md"
SOURCE = Path(__file__).with_name("rule.md")
LAUNCHER = Path(__file__).resolve().parents[1] / "delegate.py"


def update(remove=False, replace_pilot=False, with_rule=True, target=TARGET, rule=RULE):
    target, rule = (
        Path(target).expanduser().resolve(),
        Path(rule).expanduser().resolve(),
    )
    saved = json.loads(STATE.read_bytes()) if STATE.exists() else None
    if saved and (str(target), str(rule)) != (saved["target"], saved["rule"]):
        raise ValueError("This profile manages another Cline location")
    raw = target.read_bytes() if target.exists() else b"{}"
    data = json.loads(raw)
    servers = data.setdefault("mcpServers", {})
    entry = servers.get(NAME)
    current = rule.read_bytes() if rule.exists() else None
    if saved:

        def fixed_fields(config):
            return {
                k: v
                for k, v in (config or {}).items()
                if k not in ("disabled", "autoApprove", "toolPolicies")
            }

        if fixed_fields(entry) != fixed_fields(saved["installed"]):
            raise ValueError("Cline entry changed externally. Preserving your edits.")
        if saved["owns_rule"] and current != saved["installed_rule"].encode():
            raise ValueError("Cline rule changed externally. Preserving your edits.")
    elif remove:
        raise ValueError("No installation recorded")
    elif entry or (with_rule and current is not None):
        args = (entry or {}).get("args", [])
        old = Path(args[-1]) if args else None
        if not (
            replace_pilot
            and old
            and old.name == "worker.py"
            and old.is_file()
            and old.parent.name == "ClineLocal"
            and current is not None
            and old.with_name(rule.name).read_bytes() == current
        ):
            raise ValueError(
                "Existing entry or rule. Refusing to replace unrelated settings."
            )
    if not saved:
        saved = dict(
            target=str(target),
            rule=str(rule),
            previous=entry,
            previous_rule=current.decode()
            if current is not None and (with_rule or replace_pilot)
            else None,
            owns_rule=False,
        )
    if remove:
        if saved["previous"] is None:
            servers.pop(NAME, None)
        else:
            servers[NAME] = saved["previous"]
        desired = (
            saved["previous_rule"] if saved["owns_rule"] or saved["previous"] else None
        )
    else:
        conf = settings.load()
        args = ["-I", "-B", str(LAUNCHER), "--home", str(settings.HOME), "serve"]
        new = dict(
            command=sys.executable,
            args=args,
            disabled=False,
            autoApprove=[],
            timeout=conf["startup_s"] + conf["deadline_s"] + 15,
        )
        if entry:
            for key in ("disabled", "autoApprove", "toolPolicies"):
                if key in entry:
                    new[key] = entry[key]
        servers[NAME] = saved["installed"] = new
        if (
            with_rule
            and not saved["owns_rule"]
            and current is not None
            and not replace_pilot
        ):
            raise ValueError("Preserving an existing unmanaged rule")
        desired = SOURCE.read_bytes().decode() if with_rule else None
    if target.exists() and target.read_bytes() != raw:
        raise ValueError("Cline settings changed concurrently")
    target.parent.mkdir(parents=True, exist_ok=True)
    manage_rule = (
        saved["owns_rule"]
        or (with_rule and not remove)
        or (saved["previous"] is not None and (replace_pilot or remove))
    )
    if remove and not saved["owns_rule"] and saved["previous"] and current is not None:
        raise ValueError("Preserving an existing unmanaged rule")
    try:
        if manage_rule:
            rule.parent.mkdir(parents=True, exist_ok=True)
            if desired is None:
                rule.unlink(missing_ok=True)
            else:
                rule.write_bytes(desired.encode())
        target.write_text(
            json.dumps(data, indent=2, ensure_ascii=False) + "\n", encoding="utf8"
        )
        if json.loads(target.read_bytes()) != data:
            raise OSError("Settings verification failed")
        if remove:
            STATE.unlink()
        else:
            saved.update(owns_rule=with_rule, installed_rule=desired)
            settings.write(STATE, saved)
    except Exception:
        if target.exists() and target.read_bytes() != raw:
            target.write_bytes(raw)
        if manage_rule:
            if current is None:
                rule.unlink(missing_ok=True)
            else:
                rule.write_bytes(current)
        raise
    print(
        "Restored previous registration" if remove else "Registered cline-local", target
    )
