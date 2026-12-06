# hermes-subagent-acp

A [Hermes Agent](https://hermes-agent.nousresearch.com) tool plugin that delegates codebase audits, reviews, and deep checks to the official Google Antigravity (`agy`) harness over the **Agent Client Protocol (ACP)**.

## Why a tool plugin (and not a model-provider)?

Under Google's **December 1 Antigravity Additional Terms of Service (Section 6)**:
- **Permitted:** Calling the unmodified `agy` harness as a subagent or tool from another agent framework, and interacting via `agy acp`.
- **Prohibited:** Repurposing `agy` as a raw model proxy for an external agent loop, or extracting OAuth tokens.

`hermes-subagent-acp` keeps `agy` unmodified, lets `agy` run its own agent loop with its own built-in tools, never touches OAuth credentials, and exposes a single clean tool (`agy_delegate`) to Hermes.

## Safety default

`agy_delegate` defaults to `read_only=true`, blocking mutating `session/request_permission` requests during audits.

## Installation

1. Make sure `agy` is installed and signed in (`agy --version`).
2. Install the plugin:

   ```bash
   hermes plugins install Megumiiiiii/hermes-subagent-acp
   ```

   Hermes marks this as an unreviewed community source. If its install-time security scanner blocks the plugin (it spawns `agy` as a subprocess, which the scanner flags), re-run with `--force`.

3. Enable it:

   ```bash
   hermes plugins enable hermes-subagent-acp
   ```

To install for a different profile, add `-p <profile>` to both commands.

## Permissions & disclosure

Read this before enabling it on a machine that holds anything you care about.

**What runs.** The plugin starts the official `agy` CLI as a subprocess over ACP — one process per
delegation, terminated when the turn ends (SIGTERM, then SIGKILL after 5 s). It does not patch,
wrap or proxy `agy`; it talks to the documented ACP interface.

**What `agy` can reach.** Your task text and `cwd` are handed to `agy`, which then runs **its own
agent loop with its own built-in tools**. It can read files under `cwd`. `read_only=true` (the
default) denies mutating `session/request_permission` requests using a heuristic, but it is **not a
sandbox** and it does not prevent reads. Point `cwd` at a directory you are comfortable exposing.

**Quota.** Every delegation uses the Antigravity / Gemini entitlement of whichever account `agy` is
signed in to. The plugin makes no network calls of its own and never reads, copies or forwards
`agy` credentials — it only launches the CLI that is already signed in.

**Data left behind.** `agy` keeps its own conversation records in its data directory
(`~/.gemini/antigravity-cli` by default). This plugin does not write there and does not clean it up.

**Failure modes.** If `agy` is missing or not signed in, the tool returns a clear error instead of
hanging. Long runs are bounded by `HERMES_SUBAGENT_ACP_TIMEOUT` (default 300 s).

## Configuration (Optional)

| Environment Variable | Default | Description |
| --- | --- | --- |
| `HERMES_SUBAGENT_ACP_COMMAND` | `agy` | Path or command name for the `agy` binary |
| `HERMES_SUBAGENT_ACP_MODEL` | *(agy default)* | Default model ID passed to `session/set_model` |
| `HERMES_SUBAGENT_ACP_CWD` | *(current dir)* | Default working directory when `cwd` is omitted |
| `HERMES_SUBAGENT_ACP_TIMEOUT` | `300` | Turn timeout in seconds |

## How to use it (single hop)

Call `agy_delegate` directly from the main agent. No subagent, no `delegate_task`:

```
agy_delegate(task="Audit ...", cwd="/path/to/repo", read_only=true, timeout=900)
```

The main model spends one turn calling the tool and one turn relaying agy's report. The audit itself
runs inside `agy`, with its own loop and its own tools. Wrapping this in `delegate_task` only adds a
second model hop and a second copy of the task text — no extra capability.

## Testing

```bash
python -m unittest discover -s tests -v
```