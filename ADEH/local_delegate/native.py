"""Reversible JetBrains adapter for two known Cline core builds."""

import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import settings
from .install import LAUNCHER

BUILDS = {
    "9c979c4922bc147991ceaefa8973251b49e0099d5c34a4919e98bd60d499a660": "2.0.9",
    "afdaec502e99e50a10a51f977e51691621c703521cacdaba79d8649d53fa6e92": "2.0.1",
}


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def build(raw):
    version = BUILDS.get(sha(raw))
    if not version:
        raise ValueError("Unrecognized Cline core build. No change made.")
    latest = version == "2.0.9"
    src = raw.decode("utf8")
    core = Path(__file__).with_name("native.cjs").read_text(encoding="utf8")
    core = core.split("module.exports=createLocalDelegate;")[0]
    argv = [
        sys.executable,
        "-I",
        "-B",
        str(LAUNCHER),
        "--home",
        str(settings.HOME),
        "native-event",
    ]
    js = (
        """;const __ld05=(()=>{\n"""
        + core
        + """
    const [exe,...args]="""
        + json.dumps(argv)
        + """;
    return createLocalDelegate(packet=>new Promise(resolve=>{
      const child=require('node:child_process').execFile(exe,args,
        {windowsHide:true,timeout:8000,maxBuffer:32768},(err,data)=>{
        if (err) return resolve({});
        try {resolve(JSON.parse(data))} catch {resolve({})}
      });
      child.stdin.on('error',()=>{});
      child.stdin.end(JSON.stringify(packet));
    }));
    })();
    """
    )

    def once(anchor, replacement):
        nonlocal src
        if src.count(anchor) != 1:
            raise ValueError("Core structure mismatch: " + anchor)
        src = src.replace(anchor, replacement)

    # Keep the host's original mode switch, message history and provider selection.
    controller = "ukr" if latest else "TEr"
    once(
        "this.mode=new " + controller + "({",
        "this.mode=new " + controller + "({ldOwner:this,",
    )
    once(
        "t,{autoContinue:d,userContinuationPrompt:d?f:void 0",
        't,{ldApproved:d&&typeof s?.text==="string"?s.text:void 0,autoContinue:d,userContinuationPrompt:d?f:void 0',
    )
    a = "async performRebuildSessionForMode(t,r){"
    once(
        a,
        a
        + "if((r.ldApproved||r.ldState)&&!await __ld05.validate(this.options.ldOwner,t,r))return !1;",
    )
    # Internal continuation is not emitted as a fabricated user feedback message.
    a = ":qRi;if(I||" if latest else ":KSi;if(T||"
    once(a, ":(r.ldText||" + a[1:].replace(";if", ");if"))
    a = "async togglePlanActMode(t,r){return this.mode.togglePlanActMode"
    once(
        a,
        "async togglePlanActMode(t,r){__ld05.cancel(this);return this.mode.togglePlanActMode",
    )
    a = (
        "async cancelTask(){"
        + ("if(" if latest else "")
        + 'this.turnStateTracker.set("resumable")'
    )
    once(a, a.replace("(){", "(){__ld05.cancel(this);"))
    a = "handleSessionBecameIdle(){this.sessionRebuilds?.sessionBecameIdle()"
    once(a, a + ";__ld05.idle(this)")
    var = "i" if latest else "r"
    a = "onSessionEvent:" + var + "=>{this.sessionEvents.handleSessionEvent"
    once(a, a.replace("{this.", "{__ld05.event(this," + var + ");this."))
    once(
        "this.stateManager,emitHookMessage:",
        "this.stateManager,ldOwner:this,emitHookMessage:",
    )
    hook = "mTr" if latest else "H2r"
    a = hook + "(this.options.stateManager,this.options.emitHookMessage,t.cwd)"
    once(a, a[:-1] + ",this.options.ldOwner)")
    a = "function " + hook + "(e,t,r){"
    once(a, a.replace("t,r)", "t,r,ldOwner)"))
    once(
        "async beforeTool(o){",
        "async beforeTool(o){if(ldOwner)__ld05.clearTimer(ldOwner);",
    )
    pos = src.index('"use strict";') + len('"use strict";')
    return (src[:pos] + js + src[pos:]).encode("utf8")


def install(path, remove=False):
    path = Path(path)
    if path.name != "cline-core.js" or path.is_symlink():
        raise ValueError("Expected a JetBrains cline-core.js file")
    path = path.resolve()
    folder = settings.HOME / "backups" / sha(str(path).encode())[:20]
    raw = path.read_bytes()
    meta = folder / "installation.json"
    record = json.loads(meta.read_bytes()) if meta.exists() else {}
    if record and record["path"] != str(path):
        raise ValueError("Backup mismatch")
    if record and sha(raw) == record["installed"]:
        source = (folder / record["original"]).read_bytes()
        if sha(source) != record["original"] or sha(source) not in BUILDS:
            raise ValueError("Original backup did not verify")
    elif remove:
        raise ValueError("Installed core differs. Refusing to overwrite.")
    else:
        source = raw
    data = source if remove else build(source)
    if data == raw:
        return
    node = path.with_name("node.exe")
    binary = str(node) if node.is_file() else shutil.which("node")
    if not binary:
        raise ValueError("Node is required for syntax validation")
    subprocess.run([binary, "--check", "-"], input=data, check=True, timeout=40)
    folder.mkdir(parents=True, exist_ok=True)
    backup = folder / sha(source)
    if not backup.exists():
        backup.write_bytes(source)
    if backup.read_bytes() != source or path.read_bytes() != raw:
        raise ValueError("Source or backup changed")
    try:
        path.write_bytes(data)
        if path.read_bytes() != data:
            raise OSError("Write verification failed")
        if remove:
            meta.unlink()
        else:
            settings.write(
                meta, dict(path=str(path), original=sha(source), installed=sha(data))
            )
    except Exception:
        path.write_bytes(raw)
        raise
    print("Restored" if remove else "Installed", BUILDS[sha(source)], path)


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("core", type=Path)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    install(args.core, args.remove)
