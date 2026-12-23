"""Migrate the installed compact handoff to a Cline Settings checkbox."""
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess


def sha(data):
    return hashlib.sha256(data).hexdigest()


def replace_once(text, old, new):
    if text.count(old) != 1:
        raise ValueError('Unexpected bundle structure')
    return text.replace(old, new, 1)


root = Path(os.environ.get('ADEH_CLINE_EXTENSION') or Path.home() / '.vscode/extensions/saoudrizwan.claude-dev-4.1.30')
backup = root / '.compact-handoff-backup'
manifest_path = backup / 'manifest.json'
manifest = json.loads(manifest_path.read_text(encoding='utf8'))
bundle = root / 'dist/extension.js'
package = root / 'package.json'
ui = root / 'webview-ui/build/assets/index.js'
raw, pkg, web = bundle.read_bytes(), package.read_bytes(), ui.read_bytes()
if sha(raw) != manifest['installed']['extension.js'] or sha(pkg) != manifest['installed']['package.json']:
    raise SystemExit('Installed files changed. No changes made.')

source = raw.decode('utf8')
source = replace_once(source,
    "const __clineCompactEnabled=()=>require('vscode').workspace.getConfiguration('cline').get('compactPlanHandoff',false)===true;",
    "let __clineCompactValue=false;const __clineCompactEnabled=()=>__clineCompactValue;")
source = replace_once(source, 'async resolveWebviewView(e){',
    'async resolveWebviewView(e){__clineCompactValue=this.context.globalState.get("compactPlanHandoff",false)===true;')
source = replace_once(source, 'switch(e.type){case"grpc_request":',
    'switch(e.type){case"compact_handoff_get":{await r({type:"compact_handoff_state",enabled:__clineCompactValue});break}'
    'case"compact_handoff_set":{if(typeof e.enabled==="boolean"){await this.context.globalState.update("compactPlanHandoff",e.enabled);__clineCompactValue=e.enabled;await r({type:"compact_handoff_state",enabled:__clineCompactValue})}break}'
    'case"grpc_request":')
websource = web.decode('utf8')
websource = replace_once(websource,
    'YQa=({initialModelTab:e,currentTab:t,setCurrentTab:i})=>{const{planActSeparateModelsSetting:a,mode:n,apiConfiguration:o}=hi(),{handleFieldsChange:r}=co();return x.jsxs(x.Fragment,{children:[',
    'YQa=({initialModelTab:e,currentTab:t,setCurrentTab:i})=>{const{planActSeparateModelsSetting:a,mode:n,apiConfiguration:o}=hi(),{handleFieldsChange:r}=co();return x.jsxs(x.Fragment,{children:[x.jsx(__CompactHandoffSetting,{}),')
websource += '''\nfunction __CompactHandoffSetting(){
  const [enabled,setEnabled]=z.useState(false);
  z.useEffect(()=>{
    const receive=e=>{if(e.data?.type==='compact_handoff_state')setEnabled(e.data.enabled===true)};
    window.addEventListener('message',receive);
    window.__clineVsCodeApi?.postMessage({type:'compact_handoff_get'});
    return ()=>window.removeEventListener('message',receive);
  },[]);
  return x.jsxs('div',{className:'mb-[5px]',children:[
    x.jsx(Rl,{checked:enabled,className:'mb-[5px]',onChange:e=>{
      const value=e.target.checked===true;
      setEnabled(value);
      window.__clineVsCodeApi?.postMessage({type:'compact_handoff_set',enabled:value});
    },children:'Use compact Plan handoff'}),
    x.jsx('p',{className:'text-xs mt-[5px] text-(--vscode-descriptionForeground)',children:'Start Act with the approved aim, design intent and instructions. The previous conversation stays visible.'})
  ]});
}\n'''
newraw, newweb = source.encode('utf8'), websource.encode('utf8')
original_pkg = (backup / 'package.json').read_bytes()
node = os.environ.get('ADEH_NODE') or shutil.which('node')
if not node:
    raise SystemExit('Node.js required for validation')
subprocess.run([node, '--check', '-'], input=newraw, check=True)
subprocess.run([node, '--input-type=module', '--check', '-'], input=newweb, check=True)

if '--dry-run' in __import__('sys').argv:
    print('Cline Settings checkbox patch validated')
    raise SystemExit(0)

# Remove the previous VS Code user-setting override, preserving other settings.
settings = Path(os.environ.get('APPDATA', str(Path.home()))) / 'Code/User/settings.json'
settings_raw = settings.read_bytes() if os.environ.get('ADEH_REMOVE_LEGACY_SETTING') and settings.exists() else None
settings_new = settings_raw
if settings_raw:
    import re
    pattern = rb'(?m)^[ \t]*"cline\.compactPlanHandoff"\s*:\s*true[ \t]*,?[ \t]*\r?\n'
    settings_new, count = re.subn(pattern, b'', settings_raw)
    if count > 1:
        raise SystemExit('Duplicate user setting. No changes made.')

(backup / 'index.js').write_bytes(web)
manifest['original']['index.js'] = sha(web)
manifest['installed']['extension.js'] = sha(newraw)
manifest['installed']['package.json'] = sha(original_pkg)
manifest['installed']['index.js'] = sha(newweb)
try:
    bundle.write_bytes(newraw)
    ui.write_bytes(newweb)
    package.write_bytes(original_pkg)
    manifest_path.write_text(json.dumps(manifest), encoding='utf8')
    if settings_new != settings_raw:
        settings.write_bytes(settings_new)
except OSError:
    bundle.write_bytes(raw)
    ui.write_bytes(web)
    package.write_bytes(pkg)
    raise
print('Cline Settings checkbox installed. Reload VS Code.')
