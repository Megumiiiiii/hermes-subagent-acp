# hermes-subagent-acp

A [Hermes Agent](https://hermes-agent.nousresearch.com) tool plugin that delegates codebase audits, reviews, and deep checks to the official Google Antigravity (`agy`) harness over the **Agent Client Protocol (ACP)**.

## Why a tool plugin (and not a model-provider)?

Under Google's **December 1 Antigravity Additional Terms of Service (Section 6)**:
- **Permitted:** Calling the unmodified `agy` harness as a subagent or tool from another agent framework, and interacting via `agy acp`.
- **Prohibited:** Repurposing `agy` as a raw model proxy for an external agent loop, or extracting OAuth tokens.

`hermes-subagent-acp` keeps `agy` unmodified, lets `agy` run its own agent loop with its own built-in tools, never touches OAuth credentials, and exposes a single clean tool (`agy_delegate`) to Hermes.

## Non-blocking UX with Hermes `delegate_task`

When Hermes's main agent spawns a cheap built-in subagent (`delegate_task`) and that subagent calls `agy_delegate`:
- Your main Hermes chat stays **non-blocking** (you can keep chatting without waiting).
- UIs like [icyteru](https://github.com/Megumiiiiii/icyteru) render the native `SubagentGroup` progress card automatically.
- `agy_delegate` defaults to `read_only=true`, blocking mutating `session/request_permission` requests during audits.

## Installation

1. Make sure `agy` is installed and signed in (`agy --version`).
2. Clone this repo into your Hermes plugins directory:
   ```bash
   git clone https://github.com/Megumiiiiii/hermes-subagent-acp ~/.hermes/plugins/hermes-subagent-acp
   ```
3. Enable the plugin:
   ```bash
   hermes plugins enable hermes-subagent-acp
   ```

## Configuration (Optional)

| Environment Variable | Default | Description |
| --- | --- | --- |
| `HERMES_SUBAGENT_ACP_COMMAND` | `agy` | Path or command name for the `agy` binary |
| `HERMES_SUBAGENT_ACP_MODEL` | *(agy default)* | Default model ID passed to `session/set_model` |
| `HERMES_SUBAGENT_ACP_CWD` | *(current dir)* | Default working directory when `cwd` is omitted |
| `HERMES_SUBAGENT_ACP_TIMEOUT` | `300` | Turn timeout in seconds |

## Suggested Hermes Instruction / Skill Snippet

> When asked to perform a deep codebase audit, security review, or full verification, spawn a `delegate_task` subagent and instruct it to call `agy_delegate(task=..., cwd=..., read_only=true)`.

## Testing

```bash
python -m unittest discover -s tests -v
```
