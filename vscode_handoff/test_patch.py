import os
from pathlib import Path
import subprocess
import unittest

from patch import build, digest, ORIGINAL


class PatchTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        root = Path(os.environ.get("USERPROFILE", str(Path.home()))) / ".vscode/extensions/saoudrizwan.claude-dev-4.1.30"
        cls.raw = (root / ".compact-handoff-backup/extension.js").read_bytes()
        cls.source = build(cls.raw).decode("utf8")

    def test_rejects_other_bundles(self):
        self.assertEqual(digest(self.raw), ORIGINAL)
        with self.assertRaises(ValueError):
            build(b"unexpected")

    def test_syntax(self):
        subprocess.run(["node", "--check", "-"], input=self.source.encode("utf8"), check=True)

    def test_brief_and_default(self):
        helper = self.source[self.source.index("const __clineCompactEnabled="):self.source.index("var c8u=")]
        script = """const assert=require('node:assert/strict');
let enabled=false;
const requireVscode=()=>({workspace:{getConfiguration:()=>({get:()=>enabled})}});
""" + helper.replace("require('vscode')", "requireVscode()") + """
assert.equal(__clineCompactEnabled(),false);
enabled=true;
assert.equal(__clineCompactEnabled(),true);
assert.equal(__clineCompactBrief('Plan\\n<act-handoff>\\nAim: fix\\nDesign intent: simple\\nInstructions: test\\n</act-handoff>'),'Aim: fix\\nDesign intent: simple\\nInstructions: test');
assert.equal(__clineCompactBrief('missing'),null);
assert.equal(__clineCompactBrief('<act-handoff>\\n'+'x'.repeat(12001)+'\\n</act-handoff>'),null);
"""
        subprocess.run(["node", "-"], input=script.encode("utf8"), check=True)

    def test_history_is_only_removed_for_compact_handoff(self):
        self.assertIn('initialMessages:r.__compactHandoff?[]:f,disposeReason:"modeChange"', self.source)
        self.assertIn('let C=r.__compactHandoff?I:I?await this.options.resolveContextMentions(I):ldi;', self.source)


if __name__ == "__main__":
    unittest.main()
