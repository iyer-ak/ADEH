# ADEH

**Agent Delegation and Escalation Handler** coordinates work between a planning model and a local implementation model. It tracks approved steps and returns blocked work to the planner for review.

[Installation and usage](LocalDelegate/README.md) · [Download ADEH 0.7.1](outputs/ADEH-0.7.1.zip)

## Upgrading from Local Delegate 0.7.0

Version 0.7.1 changes the display name. Keep your existing checkout in place and run commands from `LocalDelegate/`. The Python package `local_delegate`, profile `~/.local-delegate`, environment variable `LOCAL_DELEGATE_HOME`, MCP server `cline-local` and plan markers are unchanged. No settings or history migration is needed.

1. Finish active tasks and close the IDE. Update the checkout in place.
2. If you installed the optional JetBrains settings tab, [remove the tab](LocalDelegate/README.md#android-studio-settings) before updating the native adapter. Reapply the adapter if installed, then reinstall the tab if you use it.
3. If you installed the managed Cline rule, rerun `python delegate.py install-cline` with your original options to refresh the wording. Skip this step for tools-only setups. Restart Cline.

The 0.7.0 ZIP, roadmap and its build files retain the original name as historical records.
