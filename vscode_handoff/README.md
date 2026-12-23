# VS Code compact Plan handoff

## ADEH integration

The installed VS Code Cline 4.1.30 patch also adds **ADEH settings** under Cline → Settings → Features. Expand it to configure supervision, timing, evaluation, routing and runtime limits. It uses the same private ADEH profile as Android Studio.

1. Reload VS Code. In Cline, enable separate Plan and Act models and hooks. Select your frontier Plan provider and OpenAI Compatible Act provider. Set the Act model ID to the absolute GGUF path and the Base URL to your running llama.cpp `/v1` endpoint.
2. Open ADEH settings, review the selected model and endpoint, and save. Run model evaluation if desired. Enable local delegation and automatic switching for supervised handbacks.
3. Start a new Plan task. The ADEH rule asks Plan to call `act_plan` and finish with `LD-PLAN <plan_id>`. Approve using Cline's native button. The adapter enrolls the milestone and sends the brief to Act.
4. On a monitored stop or completion, Plan receives the evidence for review. A repair response ending with `LD-RETURN <plan_id>` starts another bounded attempt. A response without that line ends the chain.

The MCP registration, global rule and PreToolUse/PostToolUse hooks from ADEH must be installed and enabled. The existing installation on this machine was retained. Manual mode changes break the automatic chain. The extension patch is unofficial and tied to 4.1.30. VS Code integration has offline syntax and simulated transition tests, and needs an interactive Cline run for end-to-end verification.

For a fresh installation, run the scripts below after the standard ADEH MCP and hook setup described in `../ADEH/README.md`. Close VS Code first. Keep this checkout and its Python interpreter in place.

```powershell
$extension = "$env:USERPROFILE\.vscode\extensions\saoudrizwan.claude-dev-4.1.30"
python vscode_handoff/patch.py $extension
python vscode_handoff/cline_ui.py
python vscode_handoff/move_to_features.py
python vscode_handoff/install_adeh.py
```

To restore stock Cline, close VS Code and run `python vscode_handoff/patch.py $extension --remove`. This restores all three original files after verifying the installed hashes.

## Compact handoff

This patch targets the installed Cline 4.1.30 bundle. It adds **Use compact Plan handoff** to Cline Settings → Features. The checkbox defaults to off and is saved in Cline's extension state. Reload VS Code after installing or removing the patch.

When enabled, Plan is asked to include a self-contained `<act-handoff>` block containing the aim, design intent and implementation instructions. On a Plan-to-Act switch, Cline starts the Act model with that block and any text entered in the switch dialog. The prior conversation remains visible in the task UI. Normal system instructions, tools, permissions and any subsequent tool results still apply. The setting applies to all Plan-to-Act switches, regardless of provider.

If Plan omitted the block, switching is stopped. Ask Plan to finish with the block, or disable the setting for the normal switch. The block is limited to 12,000 characters. Attachments supplied in the switch dialog are retained. Review the brief for missing constraints before approving. Plan-to-Act compaction does not reduce the context used by later Plan reviews.

## Installation and removal

The installed patch is reversible using the backup inside the extension directory. The scripts require Python and Node.js. Close VS Code before running them. Extension updates can replace the patch, and other Cline versions are deliberately rejected.

```powershell
$extension = "$env:USERPROFILE\.vscode\extensions\saoudrizwan.claude-dev-4.1.30"
python vscode_handoff/patch.py $extension --dry-run
python vscode_handoff/patch.py $extension
python vscode_handoff/cline_ui.py --dry-run
python vscode_handoff/cline_ui.py
python vscode_handoff/move_to_features.py
python vscode_handoff/patch.py $extension --remove
```

Removal verifies the installed files and originals before restoring them. If Cline has updated or files have changed, the script stops. The original files are in `.compact-handoff-backup` under the extension directory.
