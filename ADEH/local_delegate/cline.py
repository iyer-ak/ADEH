"""Cline adapter. Configuration is reloaded at each tool boundary."""

import json
import sys

from . import __version__, engine, supervisor
from .engine import KINDS, delegate, outcome, profile


def status():
    result = {k: v for k, v in engine.CONFIG.items() if k not in ("endpoint", "model")}
    result.update(
        model=engine.MODEL.name,
        configured=bool(engine.CONFIG["model"] and engine.CONFIG["endpoint"]),
    )
    return result


def tool(name, description, properties, required):
    return dict(
        name=name,
        description=description,
        inputSchema=dict(
            type="object",
            properties=properties,
            required=required,
            additionalProperties=False,
        ),
    )


TEXT = {"type": "string", "minLength": 1, "maxLength": 2000}
LIST = {"type": "array", "items": TEXT, "minItems": 1, "maxItems": 20}
ID = {"plan_id": {"type": "string", "pattern": "^[a-f0-9]{24}$"}}
TOOLS = [
    tool(
        "act_plan",
        "Frontier Plan only. Store a milestone and exact user-approved verification commands locally. Use the configured Act endpoint only.",
        {
            "aim": TEXT,
            "design": TEXT,
            "requirements": LIST,
            "steps": LIST,
            "checks": LIST,
            "kind": {"type": "string", "enum": KINDS},
        },
        ["aim", "design", "requirements", "steps", "checks"],
    ),
    tool(
        "act_begin",
        "First Act tool after approval. Retrieve the selected plan and enroll this Cline task.",
        ID,
        ["plan_id"],
    ),
    tool(
        "act_review",
        "Frontier Plan review. Read handoff and tool progress for this plan.",
        ID,
        ["plan_id"],
    ),
    tool(
        "local_settings",
        "Show current delegation policy and selected model without paths.",
        {},
        [],
    ),
    tool(
        "local_profile",
        "Measured speeds, interview results and verified local outcomes by category.",
        {},
        [],
    ),
    tool(
        "delegate_local",
        "Ask the local worker for one bounded candidate. Lead must verify or take over.",
        {
            "kind": {"type": "string", "enum": KINDS},
            "task": {"type": "string", "maxLength": 32768},
            "format": {"type": "string", "enum": ["text", "python", "json"]},
            "max_tokens": {"type": "integer", "minimum": 64, "maximum": 8192},
        },
        ["kind", "task"],
    ),
    tool(
        "grade_local",
        "Record one independent verification result for an unmodified local candidate.",
        {"id": {"type": "string"}, "passed": {"type": "boolean"}},
        ["id", "passed"],
    ),
]


def dispatch(method, params):
    if method == "initialize":
        version = params.get("protocolVersion")
        return dict(
            protocolVersion=version
            if version in ("2024-11-05", "2025-03-26", "2025-06-18", "2025-11-25")
            else "2025-06-18",
            capabilities={"tools": {}},
            serverInfo=dict(name="cline-local", version=__version__),
        )
    if method == "ping":
        return {}
    if method == "tools/list":
        return {"tools": TOOLS}
    if method == "resources/list":
        return {"resources": []}
    if method == "prompts/list":
        return {"prompts": []}
    if method == "tools/call":
        try:
            engine.configure()
            result = {
                "act_plan": supervisor.plan,
                "act_begin": supervisor.begin,
                "act_review": supervisor.review,
                "local_settings": status,
                "local_profile": profile,
                "delegate_local": delegate,
                "grade_local": outcome,
            }[params["name"]](**params.get("arguments", {}))
            return {"content": [dict(type="text", text=json.dumps(result))]}
        except Exception as e:
            return {
                "isError": True,
                "content": [
                    dict(
                        type="text",
                        text=str(e)
                        if isinstance(e, ValueError)
                        else "Pause for Plan review: " + type(e).__name__,
                    )
                ],
            }
    raise KeyError(method)


def serve():
    for line in sys.stdin.buffer:
        message = {}
        try:
            message = json.loads(line)
            if "id" not in message:
                continue
            reply = {"result": dispatch(message["method"], message.get("params", {}))}
        except Exception:
            reply = {"error": {"code": -32601, "message": "Unsupported request"}}
        print(json.dumps(dict(reply, jsonrpc="2.0", id=message.get("id"))), flush=True)
