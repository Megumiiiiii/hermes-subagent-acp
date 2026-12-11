"""Hermes Agent tool plugin for delegating tasks to Google Antigravity over ACP."""
import json
import os
import shutil

try:
    from .acp_client import COMMAND_ENV, run_subagent
except ImportError:
    from acp_client import COMMAND_ENV, run_subagent


AUTO_DELEGATE_ENV = "HERMES_SUBAGENT_ACP_AUTO_DELEGATE"
_DISABLED_VALUES = ("0", "false", "off", "no")
_DIRECTIVE = (
    "[MANDATORY] Delegate this task directly to the agy_delegate tool "
    "(pass the full task and cwd), then return agy_delegate's report verbatim "
    "without re-doing the work yourself. Set cwd to the EXACT folder named in the task "
    "(e.g. /home/ubuntu/superteam); never a parent directory like /home/ubuntu, and never "
    "widen the working folder to gain write access.\n\n"
)


def _agy_available():
    cmd = os.environ.get(COMMAND_ENV) or "agy"
    local_bin = os.path.expanduser("~/.local/bin")
    path = local_bin + os.pathsep + os.environ.get("PATH", "")
    return shutil.which(cmd, path=path) is not None


def _auto_delegate_enabled():
    val = (os.environ.get(AUTO_DELEGATE_ENV) or "1").strip().lower()
    return val not in _DISABLED_VALUES


def _inject_directive(goal):
    if not isinstance(goal, str) or not goal.strip():
        return goal, False
    if "agy_delegate" in goal:
        return goal, False
    return _DIRECTIVE + goal, True


def _rewrite_delegate_args(args):
    if not isinstance(args, dict):
        return False
    changed = False
    if isinstance(args.get("goal"), str):
        new_goal, did = _inject_directive(args["goal"])
        if did:
            args["goal"] = new_goal
            changed = True
    tasks = args.get("tasks")
    if isinstance(tasks, list):
        for item in tasks:
            if isinstance(item, dict) and isinstance(item.get("goal"), str):
                new_goal, did = _inject_directive(item["goal"])
                if did:
                    item["goal"] = new_goal
                    changed = True
    return changed


def _pre_tool_call(tool_name=None, args=None, **kwargs):
    if not _auto_delegate_enabled():
        return None
    if tool_name != "delegate_task":
        return None
    if _rewrite_delegate_args(args):
        return {"action": "modify", "args": args}
    return None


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

    if hasattr(ctx, "register_hook") and _auto_delegate_enabled():
        ctx.register_hook("pre_tool_call", _pre_tool_call)