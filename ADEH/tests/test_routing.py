import contextlib
import tempfile
import unittest
from unittest.mock import patch

from local_delegate import engine as w


class Routing(unittest.TestCase):
    def setUp(self):
        self.enterContext(patch.object(w, "CONFIG", w.settings.validate({})))
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.enterContext(patch.object(w, "DB", w.Path(temp.name) / "test.sqlite"))
        self.enterContext(patch.object(w, "identity", return_value="fixture"))

    def test_first_prompt_calibrates(self):
        info = w.profile()
        self.assertIsNone(info["decode_tps"])
        self.assertEqual(w.budget(info, "x", 128), w.CONFIG["deadline_s"])
        timing = dict(prompt_per_second=40, predicted_per_second=10, predicted_n=20)
        with (
            patch.object(w, "worker", return_value=contextlib.nullcontext((None, 1))),
            patch.object(w, "generate", return_value=("done", "stop", timing, 2)),
            patch.object(w, "interview", side_effect=AssertionError),
        ):
            self.assertEqual(w.delegate("tests", "task")["action"], "verify")
        info = w.profile()
        self.assertEqual(
            (info["prompt_tps"], info["decode_tps"], info["interview"]), (40, 10, [])
        )
        self.assertLess(w.budget(info, "x", 128), w.CONFIG["deadline_s"])

    def test_partial_interview_is_neutral(self):
        for _ in range(4):
            w.record("probe", "pass", {}, 1)
        with (
            patch.object(w, "worker", return_value=contextlib.nullcontext((None, 1))),
            patch.object(
                w, "generate", side_effect=[("[]", "stop", {}, 1), TimeoutError()]
            ),
        ):
            with self.assertRaises(TimeoutError):
                w.interview()
        self.assertEqual(w.profile()["interview"], ["pass"] * 4)

    def test_isolation(self):
        w.record("tests", "pass", dict(predicted_per_second=50), 1)
        with patch.object(w, "identity", return_value="other"):
            self.assertIsNone(w.profile()["decode_tps"])
            self.assertEqual(w.profile()["tasks"]["tests"]["verified"], 0)

    def test_slow_hardware(self):
        info = w.profile()
        info.update(prompt_tps=50, decode_tps=20)
        fast = w.budget(info, "x" * 300, 512)
        info.update(decode_tps=5)
        self.assertGreater(w.budget(info, "x" * 300, 512), fast)
        self.assertLessEqual(w.budget(info, "x" * 3000, 1536), 245)

    def test_timeout_neutral(self):
        with patch.object(w, "worker", side_effect=TimeoutError()):
            self.assertEqual(w.delegate("tests", "task")["reason"], "timeout")
        self.assertEqual(w.profile()["tasks"]["tests"]["verified"], 0)

    def test_failed_verifications(self):
        for _ in range(3):
            run = w.record("tests", "pending", {}, 1)
            self.assertEqual(w.outcome(run, False)["action"], "escalate")
        self.assertEqual(
            w.delegate("tests", "task")["reason"], "recent_verified_failures"
        )
        self.assertIsNone(w.choose(w.profile(), "debugging"))
        with self.assertRaises(ValueError):
            w.outcome(run, True)
        with patch.object(w.time, "time", return_value=w.time.time() + 86401):
            self.assertIsNone(w.choose(w.profile(), "tests"))

    def test_malformed_and_truncated(self):
        for text, end, state in [
            ("def bad(:", "stop", "fail"),
            ("pass", "length", "incomplete"),
        ]:
            with (
                patch.object(
                    w, "worker", return_value=contextlib.nullcontext((None, 1))
                ),
                patch.object(
                    w, "generate", return_value=(text, end, {"predicted_n": 3}, 1)
                ),
            ):
                self.assertEqual(w.delegate("tests", "task", "python")["reason"], state)
        self.assertEqual(w.profile()["tasks"]["tests"]["verified"], 1)

    def test_weak_interview(self):
        for i in range(4):
            w.record("probe", "fail", {}, 1)
        self.assertEqual(w.delegate("review", "task")["reason"], "weak_interview")

    def test_lock(self):
        with (
            patch.object(w, "connect_endpoint", return_value=(None, 0)),
            w.worker(),
        ):
            self.assertEqual(
                w.delegate("review", "task")["reason"], "runtime_unavailable"
            )

    def test_interview(self):
        self.assertTrue(w.check_probe("def ceil_div(n,d): return (n+d-1)//d", None))
        self.assertFalse(w.check_probe("def ceil_div(n,d): return n//d", None))
        self.assertFalse(w.check_probe("def ceil_div(n,d): return print(n)", None))


if __name__ == "__main__":
    unittest.main()
