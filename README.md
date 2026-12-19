# ADEH

**Agent Delegation and Escalation Handler** coordinates work between a planning model and a local implementation model. It tracks approved steps and returns blocked work to the planner for review.

[Installation and usage](ADEH/README.md) · [Download ADEH 0.8.0](outputs/ADEH-0.8.0.zip)

## Upgrading to 0.8.0

The source folder moved from `LocalDelegate/` to `ADEH/`. Run commands from `ADEH/` and update any scripts or shortcuts that use the old path. The Python package `local_delegate`, profile `~/.local-delegate`, environment variable `LOCAL_DELEGATE_HOME`, MCP server `cline-local` and plan markers are unchanged.

If Cline runs from a separate installation, updating this checkout leaves that installation on its existing version. To migrate an installation that uses the old folder, finish active tasks and close the IDE first.

1. **Before updating**, from the old folder, [remove the settings tab](ADEH/README.md#android-studio-settings) if installed, then remove the native adapter from each IDE that uses it. If you installed hooks, run `python delegate.py remove-hooks` while the old launcher path still exists.
2. Update the checkout and enter `ADEH/`. If you registered Cline, rerun `python delegate.py install-cline` with the same profile, custom paths and tools-only choice as before.
3. Reinstall the hooks, native adapters and settings tab you previously used, in that order. Restart the IDE.

If you already pulled the rename and need the old launcher for removal, extract the [0.7.1 archive](outputs/ADEH-0.7.1.zip) alongside `ADEH/` to restore `LocalDelegate/` without overwriting existing files. Use the original Python interpreter and profile.

Version 0.7.1 introduced the ADEH display name. The 0.7.0 ZIP, roadmap and its build files retain the original name as historical records.
