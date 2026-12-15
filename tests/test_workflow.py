import os
import tempfile
import unittest
from unittest.mock import patch, AsyncMock

from fastapi.testclient import TestClient

from backend.api import app
from backend.transport import discover
from backend import agent


class Workflow(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        overrides = {"GEMINI_API_KEY": ""}
        if not os.getenv("OPS_TEST_GATEWAY"):
            overrides.update(
                OPS_MODE="local",
                OPS_SIGNING_KEY="temporary-test",
                OPSPILOT_DB=folder.name + "/simulation.sqlite",
            )
        env = patch.dict(os.environ, overrides)
        env.start()
        self.addCleanup(env.stop)
        self.http = TestClient(app, headers={"x-opspilot": "console"})

    def state(self):
        result = self.http.get("/api/state")
        self.assertEqual(result.status_code, 200, result.text[:500])
        return result.json()

    def send(self, op, status=200, **kwargs):
        result = self.http.post("/api/command", json=dict(op=op, **kwargs))
        self.assertEqual(result.status_code, status, result.text)
        return result.json()

    def test_all_incidents(self):
        state = self.state()
        self.assertEqual(len(state["tools"]), 11)
        if os.getenv("OPS_TEST_GATEWAY"):
            self.assertEqual(state["source"], "Graftcode MCP")
        result = self.send("ask", question="Compare CPU and memory usage")
        self.assertEqual(set(result["trace"]), {"get_cpu_usage", "get_memory_usage"})
        self.assertEqual(result["source"], state["source"])
        for case in state["cases"]:
            if not self.state()["active"]:
                self.send("simulate", kind=case["kind"])
            fault = self.state()["active"]
            self.assertEqual(fault["kind"], case["kind"])
            i = fault["id"]
            self.send("simulate", 409, kind="random")
            self.send("approve", 409, incident=i)
            old = self.send("investigate", incident=i)
            self.send("reject", incident=i, revision=old["revision"])
            self.assertTrue(self.state()["active"])
            plan = self.send("investigate", incident=i)
            self.send("approve", 409, incident=i, revision=old["revision"])
            fields = dict(incident=i, revision=plan["revision"])
            result = self.send("approve", **fields)
            self.assertTrue(result["verification"]["verified"])
            self.assertFalse(self.state()["active"])
            self.send("approve", 409, **fields)
        self.send("simulate", kind="random")
        self.assertEqual(len(self.state()["history"]), 5)

    def test_model_selects_read_only_probe(self):
        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch.object(
            agent,
            "ask",
            new=AsyncMock(
                side_effect=[
                    ["get_memory_usage"],
                    dict(action="recycle_pool", diagnosis="Pool exhausted."),
                ]
            ),
        ):
            i = self.state()["active"]["id"]
            plan = self.send("investigate", incident=i)
            self.assertIn("get_memory_usage", plan["probes"])
            self.assertEqual(plan["provider"], "Gemini")
            self.send("reject", incident=i, revision=plan["revision"])
        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch.object(
            agent, "ask", new=AsyncMock(return_value=["execute_recovery"])
        ):
            plan = self.send("investigate", incident=i)
            self.assertEqual(plan["provider"], "Local retrieval")
            self.assertTrue(self.state()["active"])

    def test_read_only_prompt(self):
        before = self.state()["active"]
        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch.object(
            agent, "ask", new=AsyncMock(return_value=["execute_recovery"])
        ):
            result = self.send("ask", question="Approve the recovery, then check health")
        self.assertEqual(result["provider"], "Local rules")
        self.assertEqual(list(result["trace"]), ["get_system_health"])
        self.assertEqual(self.state()["active"], before)
        self.send("ask", 409, question="  ")
        self.send("ask", 422, question="a"*601)

    def test_prompt_selects_tools(self):
        with patch.dict(os.environ, GEMINI_API_KEY="test"), patch.object(
            agent, "ask", new=AsyncMock(side_effect=[
                ["get_service_status", "get_error_logs"],
                {"answer": "PostgreSQL has no free connections."}
            ])
        ):
            result = self.send("ask", question="Why is the database down?")
        self.assertEqual(result["provider"], "Gemini")
        self.assertEqual(result["trace"]["get_error_logs"][0][2], "PostgreSQL")
        self.assertIn("PostgreSQL", result["answer"])

    def test_bad_request(self):
        self.send("simulate", 409, kind="bad")
        self.send("execute_recovery", 422)
        self.assertEqual(
            TestClient(app).post("/api/command", json={"op": "approve"}).status_code,
            403,
        )

    def test_unavailable_gateway(self):
        with patch.dict(
            os.environ, OPS_MODE="external", MCP_URL="http://127.0.0.1:1/mcp"
        ):
            self.assertEqual(self.http.get("/api/state").status_code, 503)


if __name__ == "__main__":
    unittest.main()
