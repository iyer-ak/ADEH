"""Exercise the VSIX payload against an isolated copy of a stock Cline bundle."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import zipfile

HERE = Path(__file__).resolve().parent


def main():
    original = Path(sys.argv[1]) if len(sys.argv) > 1 else (
        Path.home() / '.vscode/extensions/saoudrizwan.claude-dev-4.1.30/.compact-handoff-backup')
    node = shutil.which('node')
    if not node:
        raise SystemExit('Node.js is required for this test.')
    vsix = next((HERE / 'dist').glob('*.vsix'))
    with tempfile.TemporaryDirectory(dir=HERE, ignore_cleanup_errors=True) as tmp:
        root = Path(tmp)
        with zipfile.ZipFile(vsix) as archive:
            archive.extractall(root / 'unpacked')
        payload = root / 'unpacked/extension/payload'
        cline = root / 'saoudrizwan.claude-dev-4.1.30'
        for source, destination in [('extension.js', 'dist/extension.js'),
                                    ('package.json', 'package.json'),
                                    ('index.js', 'webview-ui/build/assets/index.js')]:
            path = cline / destination
            path.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original / source, path)
        env = {**os.environ, 'USERPROFILE': str(root), 'HOME': str(root), 'APPDATA': str(root),
               'LOCAL_DELEGATE_HOME': str(root / '.local-delegate'),
               'ADEH_CLINE_EXTENSION': str(cline), 'ADEH_NODE': node}
        subprocess.run([sys.executable, '-B', str(payload / 'bootstrap.py')], env=env, check=True)
        manifest = json.loads((cline / '.compact-handoff-backup/manifest.json').read_text(encoding='utf8'))
        assert hashlib.sha256((cline / 'dist/extension.js').read_bytes()).hexdigest() == manifest['installed']['extension.js']
        assert (root / '.cline/data/settings/cline_mcp_settings.json').exists()
        assert (root / 'Documents/Cline/Hooks' / ('PreToolUse.ps1' if os.name == 'nt' else 'PreToolUse')).exists()
        subprocess.run([sys.executable, '-B', str(payload / 'bootstrap.py')], env=env, check=True)
        subprocess.run([sys.executable, '-B', str(payload / 'vscode_handoff/patch.py'),
                        str(cline), '--remove'], env=env, check=True)
        assert (cline / 'dist/extension.js').read_bytes() == (original / 'extension.js').read_bytes()
    print('Isolated installation, repeat installation and rollback passed.')


if __name__ == '__main__':
    main()
