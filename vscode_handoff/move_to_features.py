"""Move the installed handoff checkbox from API Configuration to Features."""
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
manifest_path = root / '.compact-handoff-backup/manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf8'))
ui = root / 'webview-ui/build/assets/index.js'
raw = ui.read_bytes()
if sha(raw) != manifest['installed']['index.js']:
    raise SystemExit('Cline UI changed. No changes made.')
source = raw.decode('utf8')
old = 'children:[x.jsx(__CompactHandoffSetting,{}),'
target = 'children:[e("features"),x.jsxs(e2,{children:['
if source.count(old) != 1 or source.count(target) != 1:
    raise SystemExit('Unexpected Cline UI structure. No changes made.')
source = source.replace(old, 'children:[', 1)
source = source.replace(target, target + 'x.jsx(__CompactHandoffSetting,{}),', 1)
data = source.encode('utf8')
node = os.environ.get('ADEH_NODE') or shutil.which('node')
if not node:
    raise SystemExit('Node.js required for syntax validation.')
subprocess.run([node, '--input-type=module', '--check', '-'], input=data, check=True)
if '--dry-run' in sys.argv:
    print('Features placement validated')
    raise SystemExit(0)
manifest['installed']['index.js'] = sha(data)
try:
    ui.write_bytes(data)
    manifest_path.write_text(json.dumps(manifest), encoding='utf8')
except OSError:
    ui.write_bytes(raw)
    raise
print('Moved checkbox to Feature Settings. Reload VS Code.')
