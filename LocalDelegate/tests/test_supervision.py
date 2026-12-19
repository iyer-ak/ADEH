import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_delegate import engine, hooks, settings
from local_delegate import supervisor as sv


class Supervision(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.enterContext(patch.object(settings, "HOME", self.root))
        self.enterContext(patch.object(engine, "DB", self.root / "metrics.sqlite"))
        self.enterContext(patch.object(engine, "CONFIG", settings.validate({})))
        self.enterContext(patch.object(engine, "identity", return_value="selected"))
        engine.record(
            "probe", "pass", {"predicted_per_second": 40, "prompt_per_second": 80}, 1
        )
        self.plan = sv.plan("aim", "design", ["req"], ["step"], ["test a", "test b"])
        self.run = self.plan["plan_id"]
        brief = sv.begin(self.run)
        self.assertEqual(brief["brief"]["requirements"], ["req"])
        result = self.post("mcp__cline-local__act_begin", json.dumps(brief))
        self.assertIn("monitoring active", result["contextModification"])

    def post(self, name, result="", success=True, command=""):
        return sv.hook(
            {
                "taskId": "task",
                "postToolUse": dict(
                    toolName=name,
                    parameters={"command": command},
                    result=result,
                    success=success,
                ),
            }
        )

    def pre(self, name="read_file"):
        return sv.hook({"taskId": "task", "preToolUse": {"toolName": name}})

    def test_checks(self):
        self.post("execute_command", "PASS", command="test a")
        self.assertFalse(sv.review(self.run)["passed"])
        for c in ["test a", "test b"]:
            result = self.post(
                "execute_command", "[Command completed with exit code 0]", command=c
            )
        self.assertTrue(result["cancel"])
        self.assertEqual(sv.review(self.run)["status"], "review")
        self.assertTrue(self.pre("execute_command")["cancel"])
        self.assertFalse(self.pre("read_file")["cancel"])

    def test_edit_invalidates(self):
        self.post(
            "execute_command", "[Command completed with exit code 0]", command="test a"
        )
        self.post("apply_patch")
        self.assertEqual(sv.review(self.run)["passed"], [])

    def test_cycle(self):
        for _ in range(3):
            self.post("read_file", "a")
            result = self.post("list_files", "b")
        self.assertIn("cycle", result["errorMessage"])

    def test_failure(self):
        for i in range(3):
            result = self.post("execute_command", str(i), False)
        self.assertIn("failures", result["errorMessage"])

    def test_stall(self):
        with sv.database() as db:
            s = sv.fetch(db, self.run)
            s["stall_s"] = s["stall_limit"]
            sv.store(db, s)
        self.assertIn("no new", self.pre()["errorMessage"])

    def test_deadline(self):
        with sv.database() as db:
            s = sv.fetch(db, self.run)
            s["active_s"] = s["time_limit"]
            sv.store(db, s)
        self.assertIn("active time", self.pre()["errorMessage"])

    def test_task_isolation(self):
        self.assertEqual(
            sv.hook(
                {"taskId": "other", "preToolUse": {"toolName": "attempt_completion"}}
            ),
            {"cancel": False},
        )
        self.assertTrue(self.pre("attempt_completion")["cancel"])
        self.assertEqual(sv.review(self.run)["passed"], [])

    def test_collision(self):
        hooks.update(folder=self.root)
        hooks.update(folder=self.root)
        hooks.update(True, self.root)
        path = self.root / (
            "PostToolUse.ps1" if hooks.os.name == "nt" else "PostToolUse"
        )
        path.write_text("custom")
        with self.assertRaises(ValueError):
            hooks.update(folder=self.root)
        self.assertEqual(path.read_text(), "custom")
