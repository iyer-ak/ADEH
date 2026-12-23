# ADEH

**Agent Delegation and Escalation Handler** coordinates work between a planning model and a local implementation model. It tracks approved steps and returns blocked work to the planner for review.

## Latest features

- **VS Code support** — Cline 4.1.30 integration alongside Android Studio.
- **Automatic delegation** — approved Plan milestones start local Act work.
- **Automatic escalation** — stalled or completed attempts return to Plan for review, with bounded repair retries.
- **Compact Plan → Act handoff** — optionally pass only the frontier model’s aim, design intent and instructions to the local model, reducing repeated context.
- **One-click VS Code installer** — install the bundled Cline integration from a VSIX.
- **Cline settings** — configure supervision, model evaluation, routing and timing under **Settings → Features → ADEH settings**.

[One-click VS Code installer](ide_installer/dist/adeh-cline-installer-0.1.0.vsix) · [Installation guide](INSTALLATION.md) · [Android Studio and CLI setup](ADEH/README.md)

The VS Code adapter is unofficial and has passed offline tests. Live end-to-end switching remains unverified.

[Installation and usage](ADEH/README.md) · [Download ADEH 0.8.0](outputs/ADEH-0.8.0.zip)

## How ADEH delegates work

The **Plan model** defines the task and reviews the evidence. The **Act model** performs approved work locally. You select the models in Cline. ADEH uses the task category, recorded results and configured limits to decide whether to try local work. It does not rank available models or infer task difficulty.

| Use case | MCP methods | What happens |
| --- | --- | --- |
| Inspect the current setup | `local_settings`, `local_profile` | Read enabled categories, limits, model evaluation, measured speeds and routing history. |
| Make a change in the project | `act_plan`, `act_begin` (manual mode), `act_review` | Cline runs tools with its usual permissions. ADEH tracks checks and pauses for review. |
| Get a draft, such as a test or JSON object | `delegate_local`, `grade_local` | A single model request returns a candidate without tools or file access. The caller verifies it. |

### When does the lead keep the work?

Both paths use these rules. Values below are **0.8.0 defaults**. Check `local_settings` for your effective limits.

1. **Configuration.** ADEH must be enabled, with a selected model and endpoint. The requested category must be enabled. The defaults are `implementation`, `debugging`, `tests`, `review` and `transform`.
2. **Recent results.** For each category, ADEH takes up to 20 recent pass/fail records. With at least 3 results, a score of `(passes + 1) / (results + 2)` below 0.5 routes work to the lead for 24 hours from the latest recorded trial in that sample (`recent_verified_failures`). For example, 1 pass in 3 scores 0.4. After the cooldown, a local trial is eligible again if the other conditions pass.
3. **Optional model evaluation.** Fewer than 2 passes in the latest complete 4-probe evaluation blocks local work across categories (`weak_interview`). A new complete evaluation can clear this condition. A missing evaluation is allowed, and an interrupted run preserves the previous result.

History is scoped to the machine, endpoint and model path. Candidate grades and automatic candidate failures feed the category score. Supervised Act checks are tracked separately. A routing refusal returns `review` for a plan or `escalate` for a candidate. Invalid plan inputs can instead produce a tool error.

### How a supervised change works

1. **Propose a milestone.** Plan calls `act_plan` with the aim, design, requirements, steps and distinct verification commands. Each list needs 1–20 items. Each field or item is limited to 2,000 characters, and the serialized brief to 10,000. If accepted, ADEH returns a plan ID and time limits.
2. **Approve and start.** With the [JetBrains adapter](ADEH/README.md#automatic-mode-switching-on-jetbrains), enable hooks, separate Plan and Act models and automatic switching. The hook must have seen the proposal in this task. Plan ends with `LD-PLAN <plan_id>` on its own line. Use Cline’s approval button to enter Act. Without the adapter, switch manually, call `act_begin` and wait for the monitoring confirmation before editing.
3. **Implement and check.** Act performs the approved steps. Run each planned command separately and exactly as written. ADEH requires a successful command event ending in `[Command completed with exit code 0]`. A recognized file edit clears earlier passes. A failed rerun removes that command’s pass.
4. **Review evidence.** Plan inspects the diff, tool results and requirements. Use `act_review` with the plan ID to see the stop reason, counters, passed checks and outstanding commands. Even when every command passes, Plan still decides whether the change meets the requirements.

### What triggers escalation during Act?

| Trigger | Default condition |
| --- | --- |
| Failed tools | 3 failures since the last newly passing check (`repeat_limit`). They need not be consecutive. |
| Repeated work | The same sequence of 1–3 tool calls repeats 3 times (`cycle_length`, `cycle_limit`). ADEH compares tool names, parameters and results after normalizing timing values. |
| Tool budget | 25 observed tool results per attempt (`act_turns`). |
| No new passing check | Estimated time since progress reaches the greater of 180 seconds or 2 turn allowances. |
| Total active time | Estimated time reaches the greater of 600 seconds or 4 turn allowances. |
| Generation timeout | The native adapter requests cancellation if Act is still streaming at the turn deadline. It does not terminate an external command. |
| Completion or change of model | All checks pass, Act requests completion, the native worker ends its turn, or the hook detects a changed model profile. A changed profile can require manual recovery. |

A newly passing check resets the stall timer, failure count and cycle history. Total active time and tool count continue. Hooks measure the gap from a tool result to the next proposal, capped at one turn allowance per gap. Tool execution and approval waits are excluded.

**Timing example.** With no speed data, one turn gets 245 seconds. That yields a stall limit of 490 seconds and an active limit of 980 seconds. With measured speeds, ADEH estimates prompt processing and generation time from median rates, doubles the estimate and adds 12 seconds, bounded by 30 and 245 seconds by default. The plan uses the aim and design for the prompt estimate. These limits are set when the milestone is created.

### What happens after escalation?

The native adapter returns the conversation to Plan when Cline reports the session idle. This can send conversation and tool evidence to your configured Plan provider and incur usage charges. Cline’s normal approvals still apply.

- **Repair within scope.** Plan gives specific corrections and ends with `LD-RETURN <plan_id>` using the same ID. Act starts a fresh attempt with the original brief, reset counters and all checks outstanding. The default `max_handbacks` is 3, allowing the initial attempt plus up to 3 repairs. Set it to 0 for review without automatic retries.
- **Finish or stop.** Omit the return line when complete, blocked, out of retries or facing a scope change. A broader task needs a new plan and approval.
- **Manual recovery.** Automatic approval expires after 24 hours. A restart, cancellation, session change or missing hook can interrupt the loop. Switch to Plan, inspect `act_review` and prepare a fresh milestone as needed. MCP alone cannot switch modes.

### How standalone candidates are escalated

`delegate_local` accepts text, Python or JSON requests. By default, an empty task or one over 5,600 UTF-8 bytes is rejected. ADEH also checks that prompt bytes plus requested output tokens and a 128-unit margin fit the configured context. Before generation, ADEH checks that the server reports the selected model path via `/props`. The endpoint check has a separate 40-second default timeout. The default request is 512 output tokens, capped by `max_tokens` (1,536 by default).

- **Return to the caller without a failing grade** if the request exceeds limits, the endpoint is unavailable, generation times out or the reply is incomplete.
- **Record a failure and escalate** if a completed answer is blank or fails the requested Python syntax or JSON parsing check.
- **Return `verify`** for a usable candidate. Check it independently, then call `grade_local` once with its ID and a Boolean result on the same profile. A pass returns `accept`. A failure returns `escalate`. The caller handles the next step.

For implementation details, see [routing and budgets](ADEH/local_delegate/engine.py), [tool monitoring](ADEH/local_delegate/supervisor.py), [automatic transitions](ADEH/local_delegate/bridge.py) and [settings defaults](ADEH/local_delegate/settings.py).

## Upgrading to 0.8.0

The source folder moved from `LocalDelegate/` to `ADEH/`. Run commands from `ADEH/` and update any scripts or shortcuts that use the old path. The Python package `local_delegate`, profile `~/.local-delegate`, environment variable `LOCAL_DELEGATE_HOME`, MCP server `cline-local` and plan markers are unchanged.

If Cline runs from a separate installation, updating this checkout leaves that installation on its existing version. To migrate an installation that uses the old folder, finish active tasks and close the IDE first.

1. **Before updating**, from the old folder, [remove the settings tab](ADEH/README.md#android-studio-settings) if installed, then remove the native adapter from each IDE that uses it. If you installed hooks, run `python delegate.py remove-hooks` while the old launcher path still exists.
2. Update the checkout and enter `ADEH/`. If you registered Cline, rerun `python delegate.py install-cline` with the same profile, custom paths and tools-only choice as before.
3. Reinstall the hooks, native adapters and settings tab you previously used, in that order. Restart the IDE.

If you already pulled the rename and need the old launcher for removal, extract the [0.7.1 archive](outputs/ADEH-0.7.1.zip) alongside `ADEH/` to restore `LocalDelegate/` without overwriting existing files. Use the original Python interpreter and profile.

Version 0.7.1 introduced the ADEH display name. The 0.7.0 ZIP, roadmap and its build files retain the original name as historical records.

## Contributors

- [akshaykuppu](https://github.com/akshaykuppu) — Project author
- **ChatGPT-Codex** — AI assistant for project documentation
