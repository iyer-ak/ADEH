"""Settings bridge for Cline's local webview. Only Cline supplies the Act model."""

import hashlib
import json
import sys
from pathlib import Path

from . import settings

EDITABLE = set(settings.BOUNDS) | {
    "enabled",
    "auto_switch",
    "categories",
}


def revision(cfg):
    return hashlib.sha256(json.dumps(cfg, sort_keys=True).encode()).hexdigest()


def selection(act):
    model = act.get("model")
    if (
        not isinstance(model, str)
        or not model
        or act.get("provider") not in ("openai", "openai-compatible")
    ):
        raise ValueError(
            "Select a local GGUF path under API Configuration → Act Mode → OpenAI Compatible."
        )
    path = Path(model)
    if (
        not path.is_absolute()
        or model.startswith(("//", "\\\\"))
        or path.suffix.lower() != ".gguf"
    ):
        raise ValueError("Use an absolute local GGUF path as the Act model ID.")
    if not path.is_file():
        raise ValueError("The selected Act model file is unavailable.")
    with path.open("rb") as f:
        if f.read(4) != b"GGUF":
            raise ValueError("The selected file is not a GGUF model.")
    return str(path)


def handle(req, progress=None):
    from . import engine

    op = req["op"]
    current = settings.load()
    cfg = dict(current)
    if op not in ("load", "evaluate", "save"):
        raise ValueError("Unsupported settings operation")
    problem = None
    endpoint = ""
    try:
        selected = selection(req["act"])
        endpoint = settings.endpoint_url(req["act"].get("endpoint"))
    except (OSError, ValueError) as exc:
        selected = None
        problem = str(exc)
    def version(values):
        return revision([values, endpoint])

    if op != "load":
        if problem:
            raise ValueError(problem)
        if req.get("revision") != version(current) or req.get("selected") != selected:
            raise ValueError("Selection or settings changed. Reload before continuing.")
        updates = req["values"]
        if not isinstance(updates, dict) or set(updates) - EDITABLE:
            raise ValueError("Unexpected field")
        cfg.update(updates)
        cfg = settings.validate(cfg)
    changed = bool(selected and (selected != current["model"] or endpoint != current["endpoint"]))
    if selected:
        cfg["model"] = selected
        cfg["endpoint"] = endpoint
    if op == "save":
        if version(settings.load()) != req["revision"]:
            raise ValueError("Another window saved changes. Reload to continue.")
        settings.save(cfg)
        current = cfg
        changed = False
    info = None
    if selected and not problem:
        engine.configure(cfg, req["act"].get("apiKey"))
        if op == "evaluate":
            try:
                info = engine.interview(progress)
            except PermissionError as exc:
                raise ValueError(
                    "Local Delegate is busy. Wait for the current request to finish."
                ) from exc
        else:
            info = engine.profile()
    elif op == "evaluate":
        raise ValueError(problem or "No selected Act model.")
    return dict(
        values={k: cfg[k] for k in EDITABLE},
        revision=version(current),
        selected=selected,
        changed=changed,
        problem=problem,
        profile=info,
        endpoint=endpoint,
        bounds=settings.BOUNDS,
        kinds=settings.DEFAULTS["categories"],
    )


def main():
    def emit(data):
        print(json.dumps(data, allow_nan=False), flush=True)

    try:
        req = json.loads(sys.stdin.buffer.read())
        result = handle(req, lambda n, count: emit({"step": n, "total": count}))
        emit({"data": result})
    except (ValueError, RuntimeError, OSError) as e:
        emit({"error": str(e)})
    except Exception as e:
        emit(
            {
                "error": "Local Delegate could not process settings ("
                + type(e).__name__
                + ")."
            }
        )
