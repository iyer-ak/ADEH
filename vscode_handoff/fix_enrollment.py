"""Update the installed VS Code adapter with direct proposal observation."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(data):
    return hashlib.sha256(data).hexdigest()


root = Path(os.environ.get('ADEH_CLINE_EXTENSION') or Path.home() / '.vscode/extensions/saoudrizwan.claude-dev-4.1.30')
mp = root / '.compact-handoff-backup/manifest.json'
manifest = json.loads(mp.read_text(encoding='utf8'))
bundle = root / 'dist/extension.js'
raw = bundle.read_bytes()
if sha(raw) != manifest['installed']['extension.js']:
    raise SystemExit('Cline changed since installation. No changes made.')
source = raw.decode('utf8')
start = source.index('function createVsCodeSupervision(')
end = source.index('return createVsCodeSupervision(__adehCall)', start)
native = Path(__file__).with_name('supervision.cjs').read_text(encoding='utf8').split('if(typeof module')[0]
source = source[:start] + native + '\n;' + source[end:]
old = 'async afterTool(o){let n;try{if(!i())return;'
new = 'async afterTool(o){__adeh.observe(o);let n;try{if(!i())return;'
if source.count(old) != 1:
    raise SystemExit('Unexpected tool callback. No changes made.')
source = source.replace(old, new, 1)
old = 'if(__a===false){void require("vscode").window.showWarningMessage("ADEH could not enroll this plan. Check Cline hooks, separate models, and the task proposal.");return !1;}'
new = 'if(typeof __a==="string"){void require("vscode").window.showWarningMessage(__a);return !1;}'
if source.count(old) != 1:
    raise SystemExit('Unexpected enrollment callback. No changes made.')
source = source.replace(old, new, 1)
data = source.encode('utf8')
node = os.environ.get('ADEH_NODE') or shutil.which('node')
if not node:
    raise SystemExit('Node.js required.')
subprocess.run([node, '--check', '-'], input=data, check=True)
if '--dry-run' in sys.argv:
    print('Enrollment fix validated')
    raise SystemExit(0)
manifest['installed']['extension.js'] = sha(data)
try:
    bundle.write_bytes(data)
    mp.write_text(json.dumps(manifest), encoding='utf8')
except OSError:
    bundle.write_bytes(raw)
    raise
print('Enrollment fix installed. Reload VS Code.')
