"""No gateway helper starts unless execution is explicitly requested."""
import json
import subprocess
import unittest
from unittest.mock import patch

from nvidia_dev_ai_toolkit import dispatch
from nvidia_dev_ai_toolkit.gateway import GatewayClient, PrivateContextError


def helper_result():
    return subprocess.CompletedProcess(
        args=[], returncode=0,
        stdout=json.dumps({"result": {"response": "mock reply", "usage": {}}}),
        stderr="")


class GatewayOptInTests(unittest.TestCase):
    def test_default_client_only_plans(self):
        with patch("nvidia_dev_ai_toolkit.gateway.subprocess.run",
                   return_value=helper_result()) as run:
            out = GatewayClient().run_bulk("summarise public test text")
        self.assertEqual(out["status"], "dry_run")
        self.assertFalse(out["trusted"])
        run.assert_not_called()

    def test_explicit_execution_preserved(self):
        with patch("nvidia_dev_ai_toolkit.gateway.subprocess.run",
                   return_value=helper_result()) as run:
            out = GatewayClient(dry_run=False).run_bulk("summarise public test text")
        self.assertEqual(out["status"], "ok")
        self.assertFalse(out["trusted"])
        run.assert_called_once()

    def test_dispatch_plans_by_default(self):
        step = {"kind": dispatch.KIND_GATEWAY_BULK,
                "payload": {"description": "summarise public test text"}}
        with patch("nvidia_dev_ai_toolkit.gateway.subprocess.run",
                   return_value=helper_result()) as run:
            out = dispatch.execute_step(step)
        self.assertEqual(out["gateway"]["status"], "dry_run")
        run.assert_not_called()

    def test_dispatch_explicit_execution_preserved(self):
        step = {"kind": dispatch.KIND_GATEWAY_BULK,
                "payload": {"description": "summarise public test text"}}
        with patch("nvidia_dev_ai_toolkit.gateway.subprocess.run",
                   return_value=helper_result()) as run:
            out = dispatch.execute_step(step, execute_gateway=True)
        self.assertEqual(out["gateway"]["status"], "ok")
        run.assert_called_once()

    def test_default_client_private_refusal_precedes_helper(self):
        with patch("nvidia_dev_ai_toolkit.gateway.subprocess.run") as run:
            with self.assertRaises(PrivateContextError):
                GatewayClient().run_bulk("test private prompt", private=True)
        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
