"""Install ADEH integration into the already patched Cline 4.1.30 bundle."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys


def sha(data):
    return hashlib.sha256(data).hexdigest()


def once(source, old, new):
    if source.count(old) != 1:
        raise ValueError('Unexpected Cline bundle structure: ' + old[:90])
    return source.replace(old, new, 1)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--dry-run', action='store_true')
    args = parser.parse_args()
    here = Path(__file__).resolve().parent
    root = Path(os.environ.get('ADEH_CLINE_EXTENSION') or Path.home() / '.vscode/extensions/saoudrizwan.claude-dev-4.1.30')
    backup = root / '.compact-handoff-backup'
    mp = backup / 'manifest.json'
    manifest = json.loads(mp.read_text(encoding='utf8'))
    bundle = root / 'dist/extension.js'
    ui = root / 'webview-ui/build/assets/index.js'
    raw, web = bundle.read_bytes(), ui.read_bytes()
    if sha(raw) != manifest['installed']['extension.js'] or sha(web) != manifest['installed']['index.js']:
        raise SystemExit('Cline changed since installation. No changes made.')
    if b'createVsCodeSupervision' in raw:
        raise SystemExit('ADEH is already installed.')
    adeh = here.parent / 'ADEH'
    profile = Path(os.environ.get('LOCAL_DELEGATE_HOME') or Path.home() / '.local-delegate')
    argv = [sys.executable, '-I', '-B', str(adeh / 'delegate.py'), '--home', str(profile), 'ide-settings']
    bridge = [sys.executable, '-I', '-B', str(here / 'vscode_bridge.py')]
    native = (here / 'supervision.cjs').read_text(encoding='utf8').split('if(typeof module')[0]
    host = (adeh / 'local_delegate/settings-host.cjs').read_text(encoding='utf8').split('module.exports=')[0]
    inject = '''
const __adehCall=packet=>new Promise(resolve=>{
  const [exe,...args]=BRIDGE;
  const child=require('node:child_process').execFile(exe,args,{windowsHide:true,timeout:8000,maxBuffer:65536},(err,data)=>{
    if(err)return resolve({});try{resolve(JSON.parse(data))}catch{resolve({})}
  });
  child.stdin.on('error',()=>{});child.stdin.end(JSON.stringify(packet));
});
const __adeh=(()=>{NATIVE;return createVsCodeSupervision(__adehCall)})();
const __adehSettings=(()=>{HOST;return createSettingsHost(ARGV)})();
'''.replace('BRIDGE', json.dumps(bridge)).replace('NATIVE', native).replace('HOST', host).replace('ARGV', json.dumps(argv))
    source = raw.decode('utf8')
    anchor = '"use strict";'
    pos = source.index(anchor) + len(anchor)
    source = source[:pos] + inject + source[pos:]
    source = once(source, 'async performRebuildSessionForMode(e,r){',
        'async performRebuildSessionForMode(e,r){let __a=await __adeh.prepare(this,e,r);if(typeof __a==="string"){void require("vscode").window.showWarningMessage(__a);return !1;}if(__a)r=__a;')
    source = once(source, 'async afterTool(o){let n;try{if(!i())return;',
        'async afterTool(o){__adeh.observe(o);let n;try{if(!i())return;')
    source = once(source, "a==='plan'&&e==='act'&&__clineCompactEnabled()",
        "a==='plan'&&e==='act'&&!r.__adeh&&__clineCompactEnabled()")
    source = once(source, 'handleSessionBecameIdle(){this.sessionRebuilds?.sessionBecameIdle()}',
        'handleSessionBecameIdle(){__adeh.idle(this.mode);this.sessionRebuilds?.sessionBecameIdle()}')
    source = once(source, 'onSessionEvent:i=>{this.sessionEvents.handleSessionEvent(i)',
        'onSessionEvent:i=>{__adeh.event(this.mode,i);this.sessionEvents.handleSessionEvent(i)')
    source = once(source, 'async togglePlanActMode(e,r){return this.mode.togglePlanActMode',
        'async togglePlanActMode(e,r){__adeh.cancel(this.mode);return this.mode.togglePlanActMode')
    source = once(source, 'switch(e.type){case"compact_handoff_get":',
        'switch(e.type){case"adeh_settings":{let reply;try{reply=await __adehSettings(this.controller,JSON.stringify(e.payload))}catch{reply={error:"Unable to load ADEH settings."}}await r({type:"adeh_settings_reply",id:e.id,reply});break}case"compact_handoff_get":')
    websource = web.decode('utf8')
    websource = once(websource, 'children:[e("features"),x.jsxs(e2,{children:[',
        'children:[e("features"),x.jsx(__AdehSettingsPanel,{}),x.jsxs(e2,{children:[')
    panel = (adeh / 'local_delegate/settings-tab.cjs').read_text(encoding='utf8').split('module.exports=')[0]
    panel = panel.replace('Restart Android Studio', 'Reload VS Code')
    websource += '\n' + panel + '''
let __adehPanel;
function __AdehSettingsPanel(){
  const request=payload=>new Promise(resolve=>{
    const id=Math.random().toString(36).slice(2)+Date.now();
    const receive=e=>{if(e.data?.type==='adeh_settings_reply'&&e.data.id===id){
      clearTimeout(timer);window.removeEventListener('message',receive);resolve(e.data.reply);
    }};
    const timer=setTimeout(()=>{window.removeEventListener('message',receive);resolve({error:'ADEH request timed out.'})},3600000);
    window.addEventListener('message',receive);
    window.__clineVsCodeApi?.postMessage({type:'adeh_settings',id,payload});
  });
  if(!__adehPanel)__adehPanel=localDelegateComponents(z,request).Panel;
  return x.jsx('details',{className:'mb-4',children:[
    x.jsx('summary',{style:{cursor:'pointer',fontWeight:600,padding:'8px 16px'},children:'ADEH settings'}),
    x.jsx(__adehPanel,{})]});
}
'''
    newraw, newweb = source.encode('utf8'), websource.encode('utf8')
    node = os.environ.get('ADEH_NODE') or shutil.which('node')
    if not node:
        raise SystemExit('Node.js required.')
    subprocess.run([node, '--check', '-'], input=newraw, check=True)
    subprocess.run([node, '--input-type=module', '--check', '-'], input=newweb, check=True)
    if args.dry_run:
        print('ADEH integration syntax and anchors validated')
        return
    manifest['installed']['extension.js'] = sha(newraw)
    manifest['installed']['index.js'] = sha(newweb)
    try:
        bundle.write_bytes(newraw)
        ui.write_bytes(newweb)
        mp.write_text(json.dumps(manifest), encoding='utf8')
    except OSError:
        bundle.write_bytes(raw)
        ui.write_bytes(web)
        raise
    print('ADEH integration installed. Reload VS Code.')


if __name__ == '__main__':
    main()
