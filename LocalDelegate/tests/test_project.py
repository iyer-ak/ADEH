import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_delegate import cline, engine, install, settings


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.dir = Path(tmp.name)
        self.enterContext(patch.object(settings, "CONFIG", self.dir / "settings.json"))
        self.enterContext(patch.object(install, "STATE", self.dir / "state.json"))
        self.target = self.dir / "mcp.json"
        self.rule = self.dir / "local-delegation.md"
        self.addCleanup(engine.configure)

    def test_config(self):
        for bad in (
            dict(ports=[-1]),
            dict(model="relative"),
            dict(max_tokens=99999),
            dict(enabled=1),
            dict(unknown="oops"),
            dict(categories=["misc"]),
        ):
            with self.assertRaises(ValueError):
                settings.validate(bad)
        self.assertNotIn("server", settings.DEFAULTS)

    def test_reload(self):
        settings.save(dict(enabled=False, model=str(self.dir / "secret" / "a.gguf")))
        call = lambda name, args: json.loads(
            cline.dispatch("tools/call", dict(name=name, arguments=args))["content"][0][
                "text"
            ]
        )
        status = call("local_settings", {})
        self.assertNotIn("secret", json.dumps(status))
        self.assertFalse(status["enabled"])
        self.assertEqual(
            call("delegate_local", dict(kind="tests", task="x"))["reason"],
            "disabled_by_settings",
        )
        settings.save(dict(enabled=True, categories=["review"]))
        self.assertTrue(call("local_settings", {})["enabled"])
        self.assertEqual(
            call("delegate_local", dict(kind="tests", task="x"))["reason"],
            "disabled_by_settings",
        )

    def change(self, **kwargs):
        install.update(target=self.target, rule=self.rule, **kwargs)

    def test_registration(self):
        orig = {"mcpServers": {"unrelated": {"command": "test"}}, "custom": True}
        self.target.write_text(json.dumps(orig))
        self.change()
        self.assertTrue(self.rule.exists())
        self.change(with_rule=False)
        self.assertFalse(self.rule.exists())
        self.change()
        self.change(remove=True)
        self.assertFalse(self.rule.exists())
        self.assertEqual(json.loads(self.target.read_bytes()), orig)

    def test_collision(self):
        self.rule.write_text("custom")
        with self.assertRaises(ValueError):
            self.change()
        self.assertEqual(self.rule.read_text(), "custom")

    def test_pilot(self):
        pilot = self.dir / "ClineLocal"
        pilot.mkdir()
        (pilot / "worker.py").touch()
        (pilot / self.rule.name).write_text("old rule")
        self.rule.write_text("old rule")
        orig = {
            "mcpServers": {
                "cline-local": {
                    "args": [str(pilot / "worker.py")],
                    "autoApprove": ["local_profile"],
                }
            }
        }
        self.target.write_text(json.dumps(orig))
        self.change(replace_pilot=True)
        self.change(with_rule=False)
        self.assertFalse(self.rule.exists())
        self.change()
        self.assertEqual(
            json.loads(self.target.read_bytes())["mcpServers"]["cline-local"][
                "autoApprove"
            ],
            ["local_profile"],
        )
        self.change(remove=True)
        self.assertEqual(self.rule.read_text(), "old rule")
        self.assertEqual(json.loads(self.target.read_bytes()), orig)

    def test_tools(self):
        self.assertEqual(
            {t["name"] for t in cline.TOOLS},
            {
                "act_plan",
                "act_begin",
                "act_review",
                "local_settings",
                "local_profile",
                "delegate_local",
                "grade_local",
            },
        )

    def test_old_settings(self):
        settings.CONFIG.write_text(
            json.dumps(
                dict(
                    model_dirs=["unused"],
                    ports=[11434],
                    default_dirs=True,
                    device="cpu",
                )
            )
        )
        current = settings.load()
        self.assertNotIn("device", current)
        self.assertEqual(set(current), set(settings.DEFAULTS))
        self.assertNotIn("model_dirs", current)
