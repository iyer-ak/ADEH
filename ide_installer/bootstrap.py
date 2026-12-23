"""Install the bundled ADEH integration into the Cline path supplied by VS Code."""
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ADEH = ROOT / 'ADEH'
PATCH = ROOT / 'vscode_handoff'


def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], check=True, env=os.environ.copy())


def main():
    target = Path(os.environ['ADEH_CLINE_EXTENSION']).resolve()
    if json.loads((target / 'package.json').read_text(encoding='utf8')).get('version') != '4.1.30':
        raise ValueError('Cline 4.1.30 is required.')
    manifest = target / '.compact-handoff-backup/manifest.json'
    if manifest.exists():
        record = json.loads(manifest.read_text(encoding='utf8'))
        bundle = (target / 'dist/extension.js').read_bytes()
        if (b'createVsCodeSupervision' in bundle and
                hashlib.sha256(bundle).hexdigest() == record['installed']['extension.js']):
            print('ADEH is already installed in this Cline build. Reload VS Code if needed.')
            return
        raise ValueError('An existing Cline patch was found. Restore it before installing this version.')

    sys.path.insert(0, str(ADEH))
    from local_delegate import hooks, install
    folder = Path.home() / 'Documents/Cline/Hooks'
    names = ['PreToolUse', 'PostToolUse']
    paths = [folder / (name + ('.ps1' if os.name == 'nt' else '')) for name in names]
    expected = hooks.script()
    existing = [p for p in paths if p.exists()]
    if existing:
        for p in existing:
            raw = p.read_bytes()
            if raw == expected:
                continue
            # Preserve an earlier ADEH installation's shared hooks.
            match = re.search(rb"'([^']*delegate\.py)'", raw)
            if not match or not Path(os.fsdecode(match[1])).is_file() or raw != expected.replace(
                    os.fsencode(install.LAUNCHER), match[1]):
                raise ValueError('An unrelated Cline hook exists at ' + str(p) + '. It was preserved.')
        if len(existing) != len(paths):
            raise ValueError('Only one shared hook exists. Complete or remove the previous hook installation first.')

    # Validate and patch Cline before registering the shared tools.
    run(PATCH / 'patch.py', target, '--dry-run')
    patched = False
    try:
        run(PATCH / 'patch.py', target)
        patched = True
        run(PATCH / 'cline_ui.py')
        run(PATCH / 'move_to_features.py')
        run(PATCH / 'install_adeh.py')
        run(ADEH / 'delegate.py', 'install-cline')
        if not existing:
            run(ADEH / 'delegate.py', 'install-hooks')
        print('ADEH installation complete. Reload VS Code.')
    except Exception:
        if patched:
            try:
                run(PATCH / 'patch.py', target, '--remove')
            except Exception as rollback_error:
                print('Cline rollback failed:', rollback_error, file=sys.stderr)
        raise


if __name__ == '__main__':
    try:
        main()
    except Exception as exc:
        print('ADEH installer:', exc, file=sys.stderr)
        sys.exit(1)
