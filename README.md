# ADEH

**Agent Delegation and Escalation Handler** connects a frontier Plan model with a local Act model in Cline.

## Features

### Delegation and handoff

- **Automatic Plan → Act** — start approved milestones with the selected local model.
- **Compact handoff** — optionally send the aim, design intent and instructions without the previous conversation history.
- **Structured milestones** — carry requirements, steps and exact verification commands into Act.
- **Standalone drafts** — request bounded text, Python or JSON candidates and independently grade them.
- **Task routing** — use enabled categories, recent verified results and cooldowns to decide when local work is eligible.

### Supervision and escalation

- **Automatic Act → Plan** — return stalled, failed or completed attempts for frontier review.
- **Bounded repair loops** — resume approved in-scope corrections with a configurable handback limit.
- **Verification tracking** — record passing checks and invalidate them after edits or failed reruns.
- **Loop detection** — detect repeated tool sequences and repeated failures.
- **Time and tool budgets** — limit generation, stalled work, total active time and tool calls.
- **Adaptive timing** — estimate turn budgets from measured prompt and generation speeds.
- **Progress reports** — inspect stop reasons, counters and outstanding checks with `act_review`.
- **Cline approvals** — retain normal tool permissions and user approval for the initial plan.

### Models and settings

- **Local llama.cpp support** — use an OpenAI-compatible Act endpoint with a selected GGUF model.
- **Model evaluation** — run four optional probes and view scores and speed measurements.
- **Performance history** — track results by machine, endpoint and model.
- **Configurable limits** — adjust retries, failure limits, cycles, context, timing and task categories.
- **IDE settings** — manage ADEH in Android Studio or under **VS Code Cline → Settings → Features → ADEH settings**.

### Installation and tools

- **VS Code installer** — install the bundled integration from a VSIX.
- **Android Studio adapter** — automatic switching for supported JetBrains Cline builds.
- **CLI and MCP** — use the same delegation tools, settings and profiles from the command line or Cline.
- **Rollback** — restore the original Cline files from verified backups.

## Get started

1. Download the [VS Code installer](ide_installer/dist/adeh-cline-installer-0.1.0.vsix) or follow the [installation guide](INSTALLATION.md).
2. Configure separate Plan and Act models in Cline.
3. Enable ADEH and approve a Plan milestone.

[VS Code setup](vscode_handoff/README.md) · [Android Studio and CLI guide](ADEH/README.md) · [Download ADEH 0.8.0](outputs/ADEH-0.8.0.zip)

The VS Code patch targets Cline 4.1.30. It has passed offline tests and still needs live end-to-end verification.
