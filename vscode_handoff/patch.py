"""Reversible compact Plan handoff for Cline 4.1.30 on VS Code."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess

ORIGINAL = "bd15e87ab163e38fdc67da495a975574e21414451a1d74762aa0c7cd836fa1ff"
KEY = "cline.compactPlanHandoff"
GUIDANCE = (
    "When finishing a plan, include a compact handoff block for the Act model. "
    "Use exactly these delimiters on their own lines: <act-handoff> and </act-handoff>. "
    "Inside, provide Aim, Design intent, and Instructions (including constraints, "
    "relevant file paths and verification). Make the block self-contained. "
    "Exclude exploratory history and secrets."
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(source, old, new):
    if source.count(old) != 1:
        raise ValueError("Unexpected Cline bundle structure")
    return source.replace(old, new, 1)


def build(raw):
    if digest(raw) != ORIGINAL:
        raise ValueError("Unsupported Cline bundle. No changes made.")
    source = raw.decode("utf8")
    helper = """;
const __clineCompactEnabled=()=>require('vscode').workspace.getConfiguration('cline').get('compactPlanHandoff',false)===true;
const __clineCompactBrief=(text)=>{
  if(typeof text!=='string')return null;
  const m=text.match(/(?:^|\\n)<act-handoff>\\s*\\n([\\s\\S]*?)\\n<\\/act-handoff>(?=\\s*(?:$|\\n))/);
  return m && m[1].trim() && m[1].length<=12000 ? m[1].trim() : null;
};
"""
    pos = source.index('"use strict";') + len('"use strict";')
    source = source[:pos] + helper + source[pos:]
    source = replace_once(
        source, "systemPrompt:E,enableTools:!0",
        "systemPrompt:i===\"plan\"&&__clineCompactEnabled()?E+" +
        json.dumps("\n\n" + GUIDANCE) + ":E,enableTools:!0",
    )
    source = replace_once(
        source,
        "async performRebuildSessionForMode(e,r){let i=this.options.sessions.getActiveSession(),a=i?.mode??this.options.stateManager.getGlobalSettingsKey(\"mode\");",
        "async performRebuildSessionForMode(e,r){let i=this.options.sessions.getActiveSession(),a=i?.mode??this.options.stateManager.getGlobalSettingsKey(\"mode\");"
        "if(i&&a==='plan'&&e==='act'&&__clineCompactEnabled()){"
        "let m=[...this.options.getTask()?.messageStateHandler.getClineMessages()??[]].reverse().find(x=>x.type==='say'&&['plan_completion_result','completion_result'].includes(x.say));"
        "let b=m?.say==='plan_completion_result'&&!m.partial&&__clineCompactBrief(m.text);"
        "if(!b){await require('vscode').window.showWarningMessage('Compact handoff needs a completed Plan with an <act-handoff> block. Ask Plan to finish the handoff first.');return !1;}"
        "let extra=r.userContinuationPrompt?.trim();"
        "r={...r,__compactHandoff:true,autoContinue:true,userContinuationPrompt:'Implement this approved Plan handoff.\\n\\n'+b+(extra?'\\n\\nAdditional user instructions:\\n'+extra:'')};}"
    )
    source = replace_once(source, "initialMessages:f,disposeReason:\"modeChange\"",
                          "initialMessages:r.__compactHandoff?[]:f,disposeReason:\"modeChange\"")
    source = replace_once(source, "let C=I?await this.options.resolveContextMentions(I):ldi;",
                          "let C=r.__compactHandoff?I:I?await this.options.resolveContextMentions(I):ldi;")
    return source.encode("utf8")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("extension", type=Path, help="Cline extension directory")
    parser.add_argument("--remove", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()
    root = args.extension.resolve()
    bundle, package = root / "dist/extension.js", root / "package.json"
    backup = root / ".compact-handoff-backup"
    if root.name != "saoudrizwan.claude-dev-4.1.30" and not os.environ.get("ADEH_CLINE_EXTENSION"):
        raise ValueError("Expected the Cline 4.1.30 extension directory")
    if args.remove:
        meta = json.loads((backup / "manifest.json").read_text(encoding="utf8"))
        files = [(bundle, "extension.js"), (package, "package.json")]
        if "index.js" in meta["installed"]:
            files.append((root / "webview-ui/build/assets/index.js", "index.js"))
        for path, name in files:
            if digest(path.read_bytes()) != meta["installed"][name] or digest((backup / name).read_bytes()) != meta["original"][name]:
                raise ValueError("Files changed since installation. Restore manually from backup.")
        if not args.dry_run:
            for path, name in files:
                shutil.copyfile(backup / name, path)
            shutil.rmtree(backup)
        print("Restoration validated" if args.dry_run else "Original Cline restored")
        return
    raw, pkg = bundle.read_bytes(), package.read_bytes()
    patched = build(raw)
    document = json.loads(pkg)
    if document.get("version") != "4.1.30":
        raise ValueError("Unexpected extension version")
    config = document["contributes"]["configuration"]
    if isinstance(config, list):
        config = config[0]
    config.setdefault("properties", {})[KEY] = {
        "type": "boolean", "default": False,
        "description": "Start Act with only the approved Plan handoff and user continuation instructions.",
    }
    new_pkg = (json.dumps(document, indent=2, ensure_ascii=False) + "\n").encode("utf8")
    node = os.environ.get("ADEH_NODE") or shutil.which("node")
    if not node:
        raise ValueError("Node.js is required for syntax validation")
    subprocess.run([node, "--check", "-"], input=patched, check=True)
    if args.dry_run:
        print("Patch and JavaScript syntax validated")
        return
    backup.mkdir(exist_ok=False)
    (backup / "extension.js").write_bytes(raw)
    (backup / "package.json").write_bytes(pkg)
    meta = {"original": {"extension.js": digest(raw), "package.json": digest(pkg)},
            "installed": {"extension.js": digest(patched), "package.json": digest(new_pkg)}}
    (backup / "manifest.json").write_text(json.dumps(meta), encoding="utf8")
    try:
        bundle.write_bytes(patched)
        package.write_bytes(new_pkg)
    except OSError:
        bundle.write_bytes(raw)
        package.write_bytes(pkg)
        raise
    print("Installed. Reload VS Code, then enable Cline: Compact Plan Handoff in Settings.")


if __name__ == "__main__":
    main()
