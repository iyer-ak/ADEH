import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from local_delegate import engine, ide, settings, webview


class Ide(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        root = Path(temp.name)
        self.addCleanup(engine.configure)
        self.enterContext(patch.object(settings, "CONFIG", root / "settings.json"))
        self.enterContext(patch.object(engine, "DB", root / "history.sqlite"))
        self.selected = root / "selected.gguf"
        self.selected.write_bytes(b"GGUF")
        settings.save({})
        self.act = {"provider": "openai", "endpoint": "http://localhost:8080/v1", "model": str(self.selected)}
        self.info = ide.handle(dict(op="load", act=self.act))

    def send(self, op, **changes):
        return ide.handle(
            dict(
                op=op,
                act=self.act,
                revision=self.info["revision"],
                selected=self.info["selected"],
                values={**self.info["values"], **changes},
            )
        )

    def test_selected_only(self):
        self.assertTrue(self.info["changed"])
        self.assertEqual(settings.load()["model"], "")
        with patch.object(
            engine, "interview", return_value={"interview": ["pass"]}
        ) as run:
            self.send("evaluate", cycle_limit=4)
            run.assert_called_once()
            self.assertEqual(engine.MODEL, self.selected)
            self.assertEqual(settings.load()["cycle_limit"], 3)

    def test_fields(self):
        script = (
            Path(webview.__file__)
            .with_name("settings-tab.cjs")
            .read_text(encoding="utf8")
        )
        for k in settings.BOUNDS:
            self.assertIn('["' + k + '",', script)
        self.send("save", min_success=0.62, repeat_limit=4, cycle_limit=6)
        self.assertEqual(settings.load()["cycle_limit"], 6)
        self.assertEqual(settings.load()["repeat_limit"], 4)
        self.assertEqual(settings.load()["model"], str(self.selected))
        with self.assertRaises(ValueError):
            self.send("save", min_success=0.1)

    def test_mismatch(self):
        self.act["model"] = "another"
        with self.assertRaises(ValueError):
            self.send("evaluate")

    def test_no_executable_or_model_override(self):
        for field in ("server", "model", "endpoint", "apiKey"):
            with self.assertRaises(ValueError):
                self.send("save", **{field: "other"})
        with self.assertRaises(ValueError):
            self.send("save", min_success=1.2)
        with self.assertRaises(ValueError):
            self.send("save", min_trials=10, history_window=6)
        self.assertEqual(settings.load()["endpoint"], "")

    def test_unknown_webview(self):
        with self.assertRaises(ValueError):
            webview.patch_ui(b"unsupported")
