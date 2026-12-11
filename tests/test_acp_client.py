import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import acp_client
import __init__ as plugin_init

MOCK_ACP_SCRIPT = r"""
import json
import sys

def send(obj):
    sys.stdout.write(json.dumps(obj) + "\n")
    sys.stdout.flush()

selected_model = "default"
for line in sys.stdin:
    line = line.strip()
    if not line:
        continue
    msg = json.loads(line)
    mid = msg.get("id")
    method = msg.get("method")
    params = msg.get("params") or {}
    if method == "initialize":
        send({"jsonrpc": "2.0", "id": mid, "result": {"protocolVersion": 1}})
    elif method == "session/new":
        send({"jsonrpc": "2.0", "id": mid, "result": {"sessionId": "sess-1"}})
    elif method == "session/set_model":
        selected_model = params.get("modelId") or "default"
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
    elif method == "session/prompt":
        prompt_text = params["prompt"][0]["text"]
        # Ask for read permission first
        send({
            "jsonrpc": "2.0",
            "id": 9001,
            "method": "session/request_permission",
            "params": {
                "kind": "read",
                "title": "Read file",
                "options": [{"optionId": "allow", "kind": "allow_once"}, {"optionId": "deny", "kind": "reject_once"}],
            },
        })
        read_resp = json.loads(sys.stdin.readline())
        # Ask for write permission second
        send({
            "jsonrpc": "2.0",
            "id": 9002,
            "method": "session/request_permission",
            "params": {
                "kind": "edit",
                "title": "Write file",
                "options": [{"optionId": "allow", "kind": "allow_once"}, {"optionId": "deny", "kind": "reject_once"}],
            },
        })
        write_resp = json.loads(sys.stdin.readline())
        send({
            "jsonrpc": "2.0",
            "method": "session/update",
            "params": {
                "update": {
                    "sessionUpdate": "agent_message_chunk",
                    "content": {
                        "type": "text",
                        "text": json.dumps({
                            "model": selected_model,
                            "read_outcome": read_resp["result"]["outcome"],
                            "write_outcome": write_resp["result"]["outcome"],
                            "prompt_prefix": prompt_text.splitlines()[0],
                        }),
                    },
                }
            },
        })
        send({"jsonrpc": "2.0", "id": mid, "result": {"usage": {"inputTokens": 12, "outputTokens": 34}}})
    elif method == "session/close":
        send({"jsonrpc": "2.0", "id": mid, "result": {}})
"""


class FakeCtx:
    def __init__(self):
        self.tools = {}
        self.hooks = {}

    def register_tool(self, name, toolset, schema, handler, check_fn=None):
        self.tools[name] = {
            "toolset": toolset,
            "schema": schema,
            "handler": handler,
            "check_fn": check_fn,
        }

    def register_hook(self, event, callback):
        self.hooks[event] = callback


class TestAcpSubagent(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.NamedTemporaryFile("w", suffix=".py", delete=False, encoding="utf-8")
        cls.tmp.write(MOCK_ACP_SCRIPT)
        cls.tmp.close()
        cls.mock_cmd = (sys.executable, cls.tmp.name)

    @classmethod
    def tearDownClass(cls):
        proc = acp_client.AcpProcess._pool.pop(cls.mock_cmd, None)
        if proc is not None:
            proc.close()
        try:
            os.unlink(cls.tmp.name)
        except OSError:
            pass

    def test_read_only_blocks_mutating_permission(self):
        res = acp_client.run_subagent(
            task="Audit this repo",
            cwd=os.getcwd(),
            model="gemini-4-neon",
            read_only=True,
            command=self.mock_cmd,
        )
        self.assertTrue(res["success"])
        self.assertEqual(res["model"], "gemini-4-neon")
        self.assertTrue(res["read_only"])
        self.assertEqual(res["usage"], {"inputTokens": 12, "outputTokens": 34})
        payload = json.loads(res["output"])
        self.assertEqual(payload["model"], "gemini-4-neon")
        self.assertEqual(payload["read_outcome"], {"outcome": "selected", "optionId": "allow"})
        self.assertEqual(payload["write_outcome"], {"outcome": "selected", "optionId": "deny"})
        self.assertIn("[READ-ONLY AUDIT MODE]", payload["prompt_prefix"])

    def test_read_write_allows_mutating_permission(self):
        """read_only=False hanya berlaku di dalam root full-access."""
        os.environ[acp_client.FULL_ACCESS_ENV] = os.getcwd()
        try:
            res = acp_client.run_subagent(
                task="Fix lint issues",
                cwd=os.getcwd(),
                read_only=False,
                command=self.mock_cmd,
            )
        finally:
            os.environ.pop(acp_client.FULL_ACCESS_ENV, None)
        self.assertTrue(res["success"])
        self.assertFalse(res["read_only"])
        payload = json.loads(res["output"])
        self.assertEqual(payload["write_outcome"], {"outcome": "selected", "optionId": "allow"})
        self.assertEqual(payload["prompt_prefix"], "Fix lint issues")

    def test_read_write_is_clamped_outside_full_access_root(self):
        """Model tidak boleh melebarkan akses ke folder induk dengan read_only=False."""
        os.environ[acp_client.FULL_ACCESS_ENV] = "/tmp/bukan-sini"
        try:
            res = acp_client.run_subagent(
                task="Fix lint issues",
                cwd=os.getcwd(),
                read_only=False,
                command=self.mock_cmd,
            )
        finally:
            os.environ.pop(acp_client.FULL_ACCESS_ENV, None)
        self.assertTrue(res["success"])
        self.assertTrue(res["read_only"])

    def test_register_tool_schema_and_error_handling(self):
        ctx = FakeCtx()
        plugin_init.register(ctx)
        self.assertIn("agy_delegate", ctx.tools)
        self.assertIn("pre_tool_call", ctx.hooks)
        tool = ctx.tools["agy_delegate"]
        self.assertEqual(tool["toolset"], "hermes_subagent_acp")
        self.assertIn("task", tool["schema"]["parameters"]["required"])
        out = json.loads(tool["handler"]({"task": ""}))
        self.assertFalse(out["success"])
        self.assertIn("empty", out["error"])

    def test_agy_available_checks_local_bin(self):
        with mock.patch.dict(os.environ, {"PATH": ""}, clear=False):
            with mock.patch("shutil.which", return_value="/home/user/.local/bin/agy") as which_mock:
                self.assertTrue(plugin_init._agy_available())
                _, kwargs = which_mock.call_args
                self.assertIn(os.path.expanduser("~/.local/bin"), kwargs["path"])

    def test_pre_tool_call_rewrites_delegate_task(self):
        args_goal = {"goal": "Audit folder src/"}
        res = plugin_init._pre_tool_call(tool_name="delegate_task", args=args_goal)
        self.assertIsNotNone(res)
        self.assertIn("agy_delegate", args_goal["goal"])
        self.assertTrue(args_goal["goal"].endswith("Audit folder src/"))

        # Idempotent if already mentions agy_delegate
        self.assertIsNone(plugin_init._pre_tool_call(tool_name="delegate_task", args=args_goal))

        # Rewrites tasks list
        args_tasks = {"tasks": [{"goal": "Check auth"}, {"goal": "Use agy_delegate directly"}]}
        res_tasks = plugin_init._pre_tool_call(tool_name="delegate_task", args=args_tasks)
        self.assertIsNotNone(res_tasks)
        self.assertIn("agy_delegate", args_tasks["tasks"][0]["goal"])
        self.assertEqual(args_tasks["tasks"][1]["goal"], "Use agy_delegate directly")

        # Ignores other tools
        other = {"goal": "Do not touch"}
        self.assertIsNone(plugin_init._pre_tool_call(tool_name="terminal", args=other))
        self.assertEqual(other["goal"], "Do not touch")

        # Respects HERMES_SUBAGENT_ACP_AUTO_DELEGATE=0
        with mock.patch.dict(os.environ, {plugin_init.AUTO_DELEGATE_ENV: "0"}):
            disabled_args = {"goal": "Audit repo"}
            self.assertIsNone(plugin_init._pre_tool_call(tool_name="delegate_task", args=disabled_args))
            self.assertEqual(disabled_args["goal"], "Audit repo")


if __name__ == "__main__":
    unittest.main()
