# Install ADEH

## One-click VS Code installer

1. Download [ADEH Cline Installer 0.1.0](ide_installer/dist/adeh-cline-installer-0.1.0.vsix) using **Download raw file** on GitHub.
2. Install Cline **4.1.30** and ensure Python 3.11 or newer is on `PATH`.
3. In VS Code, open **Extensions → … → Install from VSIX** and select the downloaded file.
4. Click **Install ADEH** in the notification, then **Reload Window** when prompted.
5. Open **Cline → Settings → Features → ADEH settings** to configure Plan, Act and the local endpoint.

The companion installs the bundled integration and shared ADEH tools and hooks. It preserves unrelated hooks. The patch is unofficial and requires the exact supported Cline build. If the notification was dismissed, run **ADEH: Install Cline Integration** from the Command Palette.

## Manual installation

## Requirements

- Python 3.11 or newer and Node.js on `PATH`.
- Cline in VS Code 4.1.30 for the VS Code patch. Android Studio uses the [supported JetBrains builds](ADEH/README.md#automatic-mode-switching-on-jetbrains).
- A frontier Plan provider and a running llama.cpp server for the local Act model.

Keep the checkout in a permanent location. ADEH's Cline registration and hooks refer to its Python launcher.

## Register ADEH

From the repository root in PowerShell, run the following.

```powershell
Set-Location ADEH
python delegate.py install-cline
python delegate.py install-hooks
Set-Location ..
```

If ADEH is already registered from another checkout, follow the [existing installation instructions](ADEH/README.md#add-cline) before changing its paths. These registrations and hooks are shared by Cline installations on the machine.

## VS Code

Close all VS Code windows. From the repository root, install the patch into the Cline extension.

```powershell
$extension = "$env:USERPROFILE\.vscode\extensions\saoudrizwan.claude-dev-4.1.30"
python vscode_handoff/patch.py $extension --dry-run
python vscode_handoff/patch.py $extension
python vscode_handoff/cline_ui.py
python vscode_handoff/move_to_features.py
python vscode_handoff/install_adeh.py
```

Reopen VS Code. In Cline, enable separate Plan and Act models and hooks. Set Plan to your frontier provider. Set Act to OpenAI Compatible, enter the llama.cpp Base URL including `/v1`, and use the absolute GGUF path as the model ID.

Open **Cline → Settings → Features → ADEH settings**. Review the model and endpoint, save settings, and optionally run the model evaluation. Enable local delegation and automatic switching. The **Use compact Plan handoff** option is also on the Features page.

Start a new Plan task. When Plan produces an ADEH milestone ending with `LD-PLAN <plan_id>`, approve it using Cline's button. ADEH can return the work to Plan for review and request bounded repairs.

The patch is unofficial and tied to the exact Cline build. Offline tests passed. Live VS Code switching still needs end-to-end verification. Extension updates may replace the patch.

### Restore stock VS Code Cline

Close VS Code, then run from the repository root.

```powershell
python vscode_handoff/patch.py $extension --remove
```

The script verifies and restores the original extension files. To remove the shared MCP registration and hooks, follow the [ADEH removal instructions](ADEH/README.md).

## Android Studio

Follow the [Android Studio settings and automatic mode switching guide](ADEH/README.md#android-studio-settings). It covers the supported core versions, native adapter, settings tab and removal order.
