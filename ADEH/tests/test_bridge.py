import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_delegate import bridge, engine, native, settings
from local_delegate import supervisor as sv


class Bridge(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        home = Path(temp.name)
        for mod, k, v in [
            (settings, "HOME", home),
            (engine, "DB", home / "metrics.sqlite"),
            (engine, "CONFIG", settings.validate(dict(max_handbacks=1))),
        ]:
            self.enterContext(patch.object(mod, k, v))
        self.enterContext(patch.object(engine, "identity", return_value="worker"))
        self.proposal = sv.plan("aim", "design", ["requirement"], ["step"], ["test"])
        self.run = self.proposal["plan_id"]
        sv.hook(
            dict(
                taskId="original",
                postToolUse=dict(
                    toolName="mcp__cline-local__act_plan",
                    success=True,
                    result=json.dumps(self.proposal),
                ),
            )
        )

    def send(self, op, session="original", **params):
        return bridge.transition(dict(op=op, session=session, plan=self.run, **params))

    def test_approval_and_scope(self):
        self.assertFalse(self.send("return"))
        self.assertFalse(self.send("approve", session="elsewhere"))
        self.assertEqual(self.send("approve")["mode"], "act")
        self.assertFalse(self.send("approve"))
        self.assertFalse(self.send("review"))
        self.assertFalse(self.send("return"))
        with patch.object(engine, "identity", return_value="different"):
            self.assertFalse(self.send("review", completed=True))

    def test_repair_cycle(self):
        self.send("approve")
        for _ in range(3):
            result = sv.hook(
                dict(
                    taskId="original",
                    postToolUse=dict(
                        toolName="read_file", success=False, result="failure"
                    ),
                )
            )
        self.assertTrue(result["cancel"])
        self.assertEqual(self.send("review")["mode"], "plan")
        self.assertFalse(self.send("review"))
        self.assertEqual(self.send("return")["mode"], "act")
        self.assertFalse(self.send("return"))
        self.assertEqual(self.send("review", timeout=True)["remaining"], 0)
        self.assertEqual(self.send("return"), {"closed": True})
        self.assertEqual(sv.review(self.run)["status"], "closed")

    def test_success_and_completion(self):
        self.send("approve")
        sv.hook(
            dict(
                taskId="original",
                postToolUse=dict(
                    toolName="execute_command",
                    parameters=dict(command="test"),
                    success=True,
                    result="[Command completed with exit code 0]",
                ),
            )
        )
        result = self.send("review", completed=True)
        self.assertEqual(result["passed"], 1)
        self.assertTrue(self.send("finish")["closed"])
        self.assertFalse(self.send("return"))

    def test_disable(self):
        engine.CONFIG["auto_switch"] = False
        self.assertFalse(self.send("approve"))

    def test_unknown_core(self):
        with self.assertRaises(ValueError):
            native.build(b"unknown")
