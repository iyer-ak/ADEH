# ADEH 0.8.0

**Agent Delegation and Escalation Handler** (formerly Local Delegate)

A standalone Python project for frontier planning and supervised local implementation. Cline is the first integration. Use the CLI on its own or register the MCP tools and an optional Cline rule.

## Android Studio settings

After installation, restart Android Studio and open **Cline → Settings → API Configuration → ADEH settings**. The monitor icon directly below API Configuration opens the same tab. The MCP server list describes tools and does not contain this panel.

1. Set **API Configuration → Act Mode** to OpenAI Compatible. Enter the running llama.cpp Base URL including /v1 and the absolute path to the selected local GGUF as Model ID.
2. Check the endpoint shown in ADEH. Click **Run model evaluation**. The evaluator checks the running server’s /props model_path against the selected GGUF, then sends four requests to the configured Base URL plus /chat/completions. Connection failures, authentication errors, wrong models, invalid replies and incomplete runs leave the last completed evaluation intact. The panel reports the endpoint check duration, individual grades, timestamp and median speeds.
3. Expand **Act supervision**, **Timing and evaluation**, **Routing and learning**, or **Runtime**. Save explicitly before leaving the panel. Editing the selected Act model in Cline does not update ADEH until saved. Reload if another window saved settings. The independent failure and cycle limits are applied to new plans. Settings for the outer Cline MCP timeout are separate.

The settings adapter is an unofficial, optional addition for the exact Android Studio Cline 2.0.9 build supported here. After installing the native adapter below, run the following from this project folder with the IDE closed. Replace the placeholder with your actual core path.

```text
python -B -m local_delegate.webview "PATH/TO/plugins/cline/core/2.0.9/cline-core.js"
```

It verifies both bundles and backs them up under the private ADEH profile. The new tab uses the existing unary Cline webview transport with a reserved envelope and a fixed Python entry point. It opens no settings port. For evaluation the host passes the configured OpenAI Compatible API key via stdin. The evaluator uses it only at that endpoint, blocks redirects and never saves it. Use a dedicated local key. IDE or plugin updates can replace these changes. **Remove the tab before removing or updating the native adapter** with the following command.

```text
python -B -m local_delegate.webview "PATH/TO/plugins/cline/core/2.0.9/cline-core.js" --remove
```

## Try it

Extract the archive to a permanent folder you control. Use Python 3.11 or newer. All commands below run from the extracted project folder. Use python3 in place of python if needed. There are no required pip dependencies. The optional desktop editor uses Tk.

1. Open **Settings.pyw** or run python delegate.py setup. Select the exact GGUF and enter the trusted llama.cpp Base URL including /v1. Start and configure llama.cpp yourself. Standalone and MCP candidate requests use the saved URL without a key.
2. Optionally click **Run model evaluation**. The four checks run on the current selection, including any unsaved runtime options. The results are stored for that profile. The window reports the score, endpoint check duration and median prompt and generation rates for this run. Choose **Save settings** to make your selection active in Cline. Cancel leaves the active selection unchanged.
3. Alternatively, save your selection and begin delegating. No interview is required. A new profile starts with the full configured generation deadline. Its first timed response supplies the speed estimates for the next task. Timing samples are independent of verified correctness.
4. For the command line, `python delegate.py interview` evaluates the saved selection and `python delegate.py profile` shows its history. The four local checks are a smoke test. Incomplete evaluations do not replace a previous score.
5. Try `python delegate.py run tests "Draft three boundary cases for a function that clamps numbers to [0, 10]."`. A candidate needs independent verification. Standalone candidate mode does not edit files. Native Act can edit through normal Cline tools.

Windows has been tested with llama.cpp Vulkan. POSIX locking is implemented but untested on physical hosts. Use a compatible llama-server build that reports prompt and generation timings. The application uses only explicitly selected files. It does not scan model directories, enumerate hardware or discover endpoints.

## Add Cline

Run `python delegate.py install-cline`. This registers cline-local in ~/.cline/data/settings/cline_mcp_settings.json and installs a global rule in ~/Documents/Cline/Rules/local-delegation.md. Use `install-cline --tools-only` to omit the rule. Specify `--settings-file PATH` and `--rule-file PATH` on install and removal for another Cline layout. Keep the project in place while registered.

Run `python delegate.py install-hooks` for supervised Act. This adds PreToolUse and PostToolUse under ~/Documents/Cline/Hooks. It refuses to replace unrelated scripts. These global hooks process Cline events locally. Only tasks enrolled by a successful act_begin are tracked. Enable hooks in Cline, then restart the IDE to reload the rule, MCP tools and hook list.

## Automatic mode switching on JetBrains

This optional adapter changes the installed JavaScript core of Cline for JetBrains. It is unofficial and specific to the two exact builds tested (2.0.9 and 2.0.1). It checks the original SHA-256, validates the modified JavaScript with Node, and keeps a byte-for-byte original under ~/.local-delegate/backups. It refuses unknown builds. No Cline binary or provider credentials are bundled. An IDE or plugin update may restore stock behavior. Keep the checkout and Python path stable while installed.

After install-cline and install-hooks, close the IDE for installation and run the following in the extracted project folder. Replace the example path with the path of that IDE's unpacked core. Repeat for each IDE.

```text
python -B -m local_delegate.native "PATH/TO/plugins/cline/core/VERSION/cline-core.js"
```

Restart the IDE. Set separate models in Cline. Choose a frontier provider in Plan and a local OpenAI-compatible provider in Act with the selected model, matching context limit and local URL (for example http://127.0.0.1:8080/v1). Use a dummy local credential if required. Never reuse a cloud key. ADEH does not scan or change these settings.

1. Begin a new Plan task. Give the aim, design and requirements. The frontier calls act_plan once. Check that its response summarizes the plan and ends with LD-PLAN and the returned ID on their own line. The proposal must have been observed by this task's Cline hook.
2. Use Cline's native button to approve the completed plan and enter Act. Text in a chat alone cannot authorize automatic switching. This authorizes repeated in-scope reviews for this task, including sending conversation and tool evidence to your configured Plan provider. Normal Cline permissions remain in effect. Inference can incur costs.
3. On a monitored stop or a normal worker completion, the adapter uses Cline's mode rebuild to continue the same conversation in Plan. The lead reviews the evidence. For repair it must end its response with LD-RETURN and the same ID. This resumes Act with the correction. A response without that exact line ends automatic handback. A missing marker, hook, idle event or changed session can require manual recovery. Only the original brief is enrolled. The model still interprets the scope and needs ordinary tool approvals.
4. The Act supervision tab controls automatic switching and the handback cap (default three, range zero to twenty). This limits returns to Act, not token costs. A final review can follow the last attempt. The native adapter times Act generation using the per-turn estimate, disarms on tool activity and requests cancellation if the iteration remains streaming beyond its deadline. Recovery depends on Cline reporting an idle session. It does not kill external commands. Manual cancellation, manual toggling, replacing the session, or restarting the IDE breaks the automatic chain. Approval expires after 24 hours. No unattended restart is attempted.

To uninstall the native adapter first close the IDE and restore each core before moving the project or removing the hooks.

```text
python -B -m local_delegate.native "PATH/TO/plugins/cline/core/VERSION/cline-core.js" --remove
```

## Manual fallback

Without the adapter, switch manually to Act, use act_begin and require the monitoring confirmation. On pause, switch back to Plan for act_review and create a revised milestone. This also applies to unsupported versions and clients. For native operation the internal enrollment prompt replaces act_begin. The standard MCP tools alone cannot switch modes.

### Monitoring policy

The controller measures gaps between a tool result and the next tool proposal, capped at the speed-adjusted per-turn allowance. Approval waits between pre and post events and tool runtime are excluded. This is an estimate. The Python hooks check at tool boundaries. The native adapter adds the streaming deadline described above. The default stall threshold is the larger of 180 seconds and twice the per-turn allowance. The total threshold is the larger of 600 seconds and four allowances. Configure these floors, tool count, and repeat threshold in **Act supervision**. Limits are fixed when creating each milestone.

Review is requested on 25 tool calls, three failed tools since progress, three identical cycles of length one to three, time limits, attempted completion, or passing all specified checks. The monitor recognizes an exact planned command with a successful tool event and a trailing zero exit marker in Cline's command format. Edits with recognized tool names invalidate previous passes. Different tool wrappers and shell scripts can obscure results. Treat the report as evidence for independent review. Hooks request cancellation through Cline and may be disabled or ignored by a particular client.

ADEH never starts or stops an inference server. After upgrading, restart Cline and save your Act selection in ADEH to synchronize the standalone and MCP settings. Earlier temporary-worker scores remain in history under a separate profile.

| Tool | Purpose |
| --- | --- |
| act_plan | Save a milestone for the configured Act model |
| act_begin | Retrieve the plan and enroll this task through the hook |
| act_review | Read checks, elapsed time, status and reason for review |
| local_settings | Inspect the active settings with local paths omitted |
| local_profile | Check speed estimates and verified outcomes |
| delegate_local | Request a bounded candidate or hand control back to the lead |
| grade_local | Record a pass or failure once for a pending candidate |

To remove the integration run `python delegate.py remove-hooks` and `python delegate.py remove-cline`. Other servers and local history are retained. The installer refuses conflicting entries. Existing pilot users can opt into `install-cline --replace-pilot` for a matching ClineLocal registration and original rule. Removal restores that registration. Keep its folder available. History import is separate.

## Change settings

Open **Settings.pyw** for the model, endpoint, limits and routing policy. The CLI also supports individual changes.

```text
python delegate.py settings
python delegate.py set enabled false
python delegate.py set enabled true
python delegate.py set min_trials 5
python delegate.py set min_success 0.65
python delegate.py set budget_scale 2.5
```

Settings live in ~/.local-delegate/settings.json. Edit arrays such as categories there. Use absolute paths or paths starting with ~/ and use forward slashes in JSON. Each tool request reads the settings again. Finish grading a task before changing models. Changing startup_s or deadline_s also requires rerunning install-cline to update Cline's outer timeout. Keep --tools-only if applicable. Use `python delegate.py --home PATH ...` for an isolated profile. The editor also honors LOCAL_DELEGATE_HOME.

Each profile locks one evaluation or candidate request at a time. Measurements are keyed by machine, endpoint and model path. Re-evaluate after changing runtime parameters. Reload the MCP connection after an upgrade.

## Standalone candidate routing

Each task has a separate endpoint check timeout and generation timeout. The latter estimates prefill and decode time from median rates for up to 20 samples. By default it uses 12 seconds plus budget_scale times the estimate, with a 30-second floor subject to deadline_s. A configurable candidate input limit and conservative byte estimate protect the context. Timeout, unavailable runtime and truncation hand work back without lowering the correctness score. Invalid requested Python or JSON syntax counts as a failure.

By default, for each category the last 20 graded outcomes produce a smoothed success score of (passes + 1) / (trials + 2). Below min_success after min_trials, the lead takes over for cooldown_hours from the creation time of the latest graded trial. Fewer than two passes in a complete four-probe interview directs tasks to the lead until a better interview. Rerun after changes to hardware or drivers. Rate and grade history is separated by machine, endpoint and model path. Changing inference flags alone does not reset it.

## Privacy and development

The separate supervision.sqlite file keeps briefs, verification commands, activity counters, hashed task IDs and tool fingerprints. Entries older than seven days are pruned at the next plan creation. Do not include secrets. The performance SQLite file stores measurements, labels and IDs without prompts or candidate text. Registration state contains local paths. Keep the private profile outside your shared folder. Cline and the selected lead provider may receive tasks, candidates, selected model details. Use only appropriate projects and avoid sending credentials. The settings editor and CLI control endpoint selection. MCP tools expose no settings writer.

Run `python -B -m unittest discover -s tests -v` and `node tests/native.test.cjs` for offline tests. The native mode methods were tested with simulated sessions, without paid model calls or an interactive IDE run. The CLI and MCP adapter share the same engine. Settings, the optional editor and Cline registration are separate modules. This independent project contains no Cline distribution.
