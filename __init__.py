"""Hermes Agent tool plugin for delegating tasks to Google Antigravity over ACP."""
import json
import os
import shutil

try:
    from .acp_client import COMMAND_ENV, run_subagent
except ImportError:
    from acp_client import COMMAND_ENV, run_subagent


def _agy_available():
    cmd = os.environ.get(COMMAND_ENV) or "agy"
    return shutil.which(cmd) is not None


def register(ctx):
    """Register the `agy_delegate` tool with Hermes Agent."""
    schema = {
        "name": "agy_delegate",
        "description": (
            "Delegate a codebase audit, review, verification, or deep analysis task to the "
            "official Google Antigravity (agy) subagent over ACP. agy runs with its own native "
            "tools and returns the final report."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "task": {
                    "type": "string",
                    "description": "Clear instructions for the Antigravity subagent to execute.",
                },
                "cwd": {
                    "type": "string",
                    "description": "Optional working directory path for the subagent session.",
                },
                "model": {
                    "type": "string",
                    "description": "Optional model ID override (defaults to HERMES_SUBAGENT_ACP_MODEL or agy default).",
                },
                "read_only": {
                    "type": "boolean",
                    "description": "When true (default), blocks mutating permission requests for safe audits.",
                    "default": True,
                },
                "timeout": {
                    "type": "number",
                    "description": "Optional timeout in seconds (defaults to HERMES_SUBAGENT_ACP_TIMEOUT or 300).",
                },
            },
            "required": ["task"],
        },
    }

    def handle_agy_delegate(params, **kwargs):
        params = params or {}
        try:
            result = run_subagent(
                task=params.get("task"),
                cwd=params.get("cwd"),
                model=params.get("model"),
                read_only=params.get("read_only", True),
                timeout=params.get("timeout"),
            )
            return json.dumps(result, ensure_ascii=False)
        except Exception as exc:
            return json.dumps({"success": False, "error": str(exc)}, ensure_ascii=False)

    ctx.register_tool(
        name="agy_delegate",
        toolset="hermes_subagent_acp",
        schema=schema,
        handler=handle_agy_delegate,
        check_fn=_agy_available,
    )
