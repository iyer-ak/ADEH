"""Android Studio Cline 2.0.9 settings adapter, applied above the native mode adapter."""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from . import native, settings
from .install import LAUNCHER

UI_HASH = "565f76cdf63faf163c45e8869c0f9b5a7d24fefb625087ca67a5d3a4f151e3fe"
CHANNEL = "local-delegate:settings:v1"


def fragment(name):
    src = Path(__file__).with_name(name).read_text(encoding="utf8")
    return src.split("module.exports=")[0]


def patch_ui(raw):
    if native.sha(raw) != UI_HASH:
        raise ValueError("Unsupported Cline webview. No files changed.")
    src = raw.decode()
    ui = fragment("settings-tab.cjs")
    factory = (
        """__ldUI=(()=>{"""
        + ui
        + """
      return localDelegateComponents(z,async body=>{
        const result=await or.getRelativePaths(nhe.create({uris:["""
        + json.dumps(CHANNEL)
        + """,JSON.stringify(body)]}));
        if(!result.paths?.[0])throw Error("Restart Android Studio to load the settings adapter.");
        return JSON.parse(result.paths[0]);
      });
    })(),"""
    )
    edits = [
        ('},zoe=[{id:"api-config"', "}," + factory + 'zoe=[{id:"api-config"'),
        (
            'icon:Dft},{id:"features"',
            'icon:Dft},{id:"local-delegate",name:"Local Delegate",tooltipText:"Local Delegate",headerText:"Local Delegate",icon:__ldUI.Icon},{id:"features"',
        ),
        (
            '{"api-config":zNt,general:Wta',
            '{"api-config":zNt,"local-delegate":__ldUI.Panel,general:Wta',
        ),
        (
            "const T={renderSectionHeader:Vta}",
            'const T={renderSectionHeader:Vta,openDelegate:()=>p("local-delegate")}',
        ),
        (
            "zNt=({renderSectionHeader:e,initialModelTab:t})",
            "zNt=({renderSectionHeader:e,initialModelTab:t,openDelegate:ldOpen})",
        ),
        (
            'e?.("api-config"),x.jsxs(Mv,',
            'e?.("api-config"),ldOpen&&x.jsx(__ldUI.Link,{open:ldOpen}),x.jsxs(Mv,',
        ),
    ]
    for a, b in edits:
        if src.count(a) != 1:
            raise ValueError("Unexpected settings structure: " + a)
        src = src.replace(a, b)
    return src.encode()


def patch_core(raw):
    # Cline's existing unary file bridge carries an exact two-field envelope.
    # All other requests use the unchanged original handler.
    src = raw.decode()
    signature = "async function axr(e,t){"
    if src.count(signature) != 1 or "__ldSettings06" in src:
        raise ValueError("Expected the matching native adapter")
    argv = [
        sys.executable,
        "-I",
        "-B",
        str(LAUNCHER),
        "--home",
        str(settings.HOME),
        "ide-settings",
    ]
    code = (
        ";const __ldSettings06=(()=>{"
        + fragment("settings-host.cjs")
        + "return createSettingsHost("
        + json.dumps(argv)
        + ");})();\n"
    )
    guard = (
        "if(t.uris?.length===2&&t.uris[0]==="
        + json.dumps(CHANNEL)
        + "){return qit.create({paths:[JSON.stringify(await __ldSettings06(e,t.uris[1]))]})}"
    )
    return src.replace(signature, code + signature + guard).encode()


def install(path, remove=False):
    core = Path(path).resolve()
    ui = core.parent / "extension/webview-ui/build/assets/index.js"
    if core.name != "cline-core.js" or ui.is_symlink():
        raise ValueError("Expected JetBrains Cline core")
    folder = settings.HOME / "backups" / native.sha(str(core).encode())[:20]
    original = folder / "installation.json"
    if not original.is_file():
        raise ValueError("Install the native mode adapter first.")
    parent = json.loads(original.read_bytes())
    if parent["path"] != str(core) or native.BUILDS.get(parent["original"]) != "2.0.9":
        raise ValueError(
            "Only Cline 2.0.9 with the Local Delegate adapter is supported"
        )
    before = [core.read_bytes(), ui.read_bytes()]
    meta = folder / "settings-tab.json"
    saved = json.loads(meta.read_bytes()) if meta.exists() else {}
    if saved:
        if list(map(native.sha, before)) != saved["installed"]:
            raise ValueError("Installed Cline files changed. Preserving edits.")
        sources = [(folder / value).read_bytes() for value in saved["sources"]]
    elif remove:
        raise ValueError("No settings tab installation recorded")
    else:
        sources = before
    if list(map(native.sha, sources)) != [parent["installed"], UI_HASH]:
        raise ValueError("Native core or webview differs from recorded version")
    data = sources if remove else [patch_core(sources[0]), patch_ui(sources[1])]
    if data == before:
        return
    node = core.with_name("node.exe")
    cmd = str(node) if node.is_file() else shutil.which("node")
    if not cmd:
        raise ValueError("Node required to validate bundles")
    for i, raw in enumerate(data):
        subprocess.run(
            [cmd, "--check", *(["--input-type=module"] if i else []), "-"],
            input=raw,
            check=True,
            timeout=40,
        )
    for raw in sources:
        backup = folder / native.sha(raw)
        if not backup.exists():
            backup.write_bytes(raw)
        if backup.read_bytes() != raw:
            raise ValueError("Settings tab backup failed verification")
    changed = []
    try:
        for p, expected, new in zip((core, ui), before, data):
            if p.read_bytes() != expected:
                raise ValueError("Cline updated during installation")
            changed.append((p, expected))
            p.write_bytes(new)
            if p.read_bytes() != new:
                raise OSError("Cline file verification failed")
        if remove:
            meta.unlink()
        else:
            settings.write(
                meta,
                dict(
                    sources=list(map(native.sha, sources)),
                    installed=list(map(native.sha, data)),
                ),
            )
    except Exception:
        for p, expected in reversed(changed):
            if p.read_bytes() != expected:
                p.write_bytes(expected)
        raise
    print(
        "Restored settings tab files"
        if remove
        else "Installed Local Delegate settings tab",
        core,
    )


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser()
    parser.add_argument("core", type=Path)
    parser.add_argument("--remove", action="store_true")
    args = parser.parse_args()
    install(args.core, args.remove)
