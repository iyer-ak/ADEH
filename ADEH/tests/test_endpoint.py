import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from urllib.error import HTTPError, URLError

from local_delegate import engine, ide, settings


class EndpointTests(unittest.TestCase):
    def setUp(self):
        root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.addCleanup(engine.configure)
        self.enterContext(patch.object(settings, "CONFIG", root / "settings.json"))
        self.enterContext(patch.object(engine, "DB", root / "history.sqlite"))
        self.enterContext(patch("subprocess.Popen", side_effect=AssertionError("unexpected launch")))
        self.model = root / "selected.gguf"
        self.model.write_bytes(b"GGUF")
        self.base = "http://localhost:9234/prefix/v1"
        self.act = dict(provider="openai", model=str(self.model), endpoint=self.base + "/", apiKey="private")
        info = ide.handle(dict(op="load", act=self.act))
        self.packet = dict(op="evaluate", act=self.act, values=info["values"],
                           revision=info["revision"], selected=info["selected"])
        self.open = self.enterContext(patch("urllib.request.OpenerDirector.open"))

    def props(self):
        return io.BytesIO(json.dumps(dict(model_path=str(self.model))).encode())

    def answer(self, text):
        return io.BytesIO(json.dumps(dict(model=str(self.model),
            choices=[dict(message=dict(content=text), finish_reason="stop")],
            timings=dict(prompt_per_second=12, predicted_per_second=4, predicted_n=20))).encode())

    def test_selected_endpoint_only(self):
        self.open.side_effect = [self.props()] + [self.answer(text) for text in (
            "[4,1,9,0]", "[1]", '["aa","yy","aa"]', "def ceil_div(n,d): return (n+d-1)//d")]
        result = ide.handle(self.packet)
        self.assertEqual(result["profile"]["interview"], ["pass","fail","pass","pass"])
        self.assertNotIn("private", json.dumps(result))
        calls = [c.args[0] for c in self.open.call_args_list]
        self.assertEqual([r.full_url for r in calls],
                         ["http://localhost:9234/prefix/props"] + [self.base+"/chat/completions"]*4)
        for req in calls[1:]:
            self.assertEqual(json.loads(req.data)["model"], str(self.model))
            self.assertEqual(req.get_header("Authorization"), "Bearer private")
        ide.handle(dict(self.packet, op="save"))
        self.assertNotIn("private", settings.CONFIG.read_text())
        self.assertEqual(settings.load()["endpoint"], self.base)

    def test_failures_never_grade(self):
        for result, msg in [(URLError(ConnectionRefusedError()), "Cannot reach"),
                            (URLError(TimeoutError()), "timed out"),
                            (HTTPError(self.base, 401, "", {}, None), "HTTP 401"),
                            (HTTPError(self.base, 503, "", {}, None), "HTTP 503"),
                            (io.BytesIO(b"invalid"), "Invalid server response"),
                            (io.BytesIO(b'{"model_path":"unexpected"}'), "Cannot verify")]:
            self.open.side_effect = [result]
            with self.assertRaisesRegex((RuntimeError, TimeoutError), msg):
                ide.handle(self.packet)
            self.assertEqual(engine.profile()["interview"], [])

    def test_interruption_keeps_old_score(self):
        for _ in range(4):
            engine.record("probe", "pass", {}, 0)
        self.open.side_effect = [self.props(), self.answer("wrong"), io.BytesIO(b"{}")]
        with self.assertRaisesRegex(RuntimeError, "Invalid completion"):
            ide.handle(self.packet)
        self.assertEqual(engine.profile()["interview"], ["pass"]*4)

    def test_no_fallback_or_stale_selection(self):
        for url in ("", "file:///tmp", "http://user:password@localhost/v1", "http://localhost:8099/v1"):
            self.act["endpoint"] = url
            with self.assertRaises(ValueError):
                ide.handle(self.packet)
        self.open.assert_not_called()
