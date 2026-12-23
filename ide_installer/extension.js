const vscode = require('vscode');
const fs = require('fs');
const path = require('path');
const cp = require('child_process');

function pythonCommand() {
  const candidates = process.platform === 'win32'
    ? [['py', '-3'], ['python'], ['python3']]
    : [['python3'], ['python']];
  return candidates.find(([exe, ...args]) => {
    const r = cp.spawnSync(exe, [...args, '-c',
      'import sys;sys.exit(0 if sys.version_info >= (3,11) else 1)'],
      {timeout: 8000, windowsHide: true});
    return r.status === 0;
  });
}

function run(exe, args, env, output) {
  return new Promise((resolve, reject) => {
    const child = cp.spawn(exe, args, {env, windowsHide: true, stdio: ['ignore', 'pipe', 'pipe']});
    child.stdout.on('data', b => output.append(b.toString()));
    child.stderr.on('data', b => output.append(b.toString()));
    child.on('error', reject);
    child.on('close', code => code === 0 ? resolve() : reject(Error('Installer exited with code ' + code)));
  });
}

function activate(context) {
  const output = vscode.window.createOutputChannel('ADEH Installer');
  context.subscriptions.push(output);
  let busy = false;
  const install = async () => {
    if (busy) return;
    const cline = vscode.extensions.getExtension('saoudrizwan.claude-dev');
    if (!cline) {
      const action = await vscode.window.showWarningMessage('Install Cline 4.1.30 first.', 'Open Cline');
      if (action) await vscode.commands.executeCommand('workbench.extensions.search', '@id:saoudrizwan.claude-dev');
      return;
    }
    if (cline.packageJSON.version !== '4.1.30') {
      vscode.window.showErrorMessage('ADEH currently supports Cline 4.1.30. Select that version in Cline’s extension menu.');
      return;
    }
    const python = pythonCommand();
    if (!python) {
      vscode.window.showErrorMessage('ADEH requires Python 3.11 or newer on PATH.');
      return;
    }
    busy = true;
    try {
      const runtime = path.join(context.globalStorageUri.fsPath, 'runtime', context.extension.packageJSON.version);
      fs.mkdirSync(runtime, {recursive: true});
      fs.cpSync(path.join(context.extensionPath, 'payload'), runtime, {recursive: true, force: true});
      const env = {...process.env, ADEH_CLINE_EXTENSION: cline.extensionPath,
        ADEH_NODE: process.execPath, ELECTRON_RUN_AS_NODE: '1'};
      await vscode.window.withProgress({location: vscode.ProgressLocation.Notification,
        title: 'Installing ADEH into Cline'}, async () => {
        await run(python[0], [...python.slice(1), '-B', path.join(runtime, 'bootstrap.py')], env, output);
      });
      const action = await vscode.window.showInformationMessage('ADEH is installed. Reload VS Code to activate it.', 'Reload Window');
      if (action) await vscode.commands.executeCommand('workbench.action.reloadWindow');
    } catch (error) {
      output.show(true);
      vscode.window.showErrorMessage('ADEH installation failed. See the ADEH Installer output. ' + error.message);
    } finally { busy = false; }
  };
  context.subscriptions.push(vscode.commands.registerCommand('adeh.install', install));
  if (!context.globalState.get('adeh.installPromptShown')) {
    context.globalState.update('adeh.installPromptShown', true);
    vscode.window.showInformationMessage(
      'Install ADEH into Cline? This patches Cline and registers shared ADEH tools and hooks.',
      'Install ADEH', 'Later').then(action => { if (action === 'Install ADEH') install(); });
  }
}
function deactivate() {}
module.exports = {activate, deactivate};
