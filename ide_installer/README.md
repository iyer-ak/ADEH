# ADEH Cline Installer

Install this VSIX in VS Code using **Extensions → … → Install from VSIX**. Install Cline 4.1.30 first and ensure Python 3.11 or newer is available on PATH. Select **Install ADEH** in the notification. You can also run **ADEH: Install Cline Integration** from the Command Palette.

The installer patches the installed Cline extension, registers the shared ADEH MCP tools and hooks, and offers to reload VS Code. Existing unrelated hooks are preserved. The patch is unofficial and specific to Cline 4.1.30.

After reload, open **Cline → Settings → Features → ADEH settings**. Enable hooks and separate Plan and Act models in Cline. Configure your frontier Plan provider and OpenAI Compatible Act provider with the llama.cpp endpoint and GGUF model path. Save the ADEH settings.

The installer stores its runtime in VS Code's extension storage. Cline updates may replace the patch. For manual rollback and details, see the [project installation guide](https://github.com/iyer-ak/ADEH/blob/codex/vscode-adeh/INSTALLATION.md).

## Build from source

From the repository root, run `python ide_installer/build.py`. The VSIX is written to `ide_installer/dist/`. No npm packages are required. The optional `python ide_installer/test_bootstrap.py` test uses the original Cline files in an existing `.compact-handoff-backup` folder.
