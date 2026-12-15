import hashlib
import hmac
import json
import os
import tempfile
import unittest
from unittest.mock import patch
from backend.receiver.ops import Operations


class Receiver(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        env = patch.dict(
            os.environ, OPSPILOT_DB=folder.name + "/sim.sqlite", OPS_SIGNING_KEY="test"
        )
        env.start()
        self.addCleanup(env.stop)

    def test_tampered_signature(self):
        result = json.loads(
            Operations.execute_recovery(1001, "recycle_pool", "invalid")
        )
        self.assertIn("error", result)

    def test_wrong_runbook(self):
        proof = hmac.new(b"test", b"1001:rotate_worker", hashlib.sha256).hexdigest()
        result = json.loads(Operations.execute_recovery(1001, "rotate_worker", proof))
        self.assertIn("error", result)

    def test_replay_preserves_recovery_time(self):
        proof = hmac.new(b"test", b"1001:recycle_pool", hashlib.sha256).hexdigest()

        def execute():
            Operations.execute_recovery(1001, "recycle_pool", proof)
            return json.loads(Operations.get_system_snapshot())["history"][0]["end"]

        end = execute()
        self.assertTrue(end)
        self.assertEqual(end, execute())

    def test_no_double_start(self):
        self.assertIn("error", json.loads(Operations.simulate_random_incident()))

    def test_chart_matches_snapshot(self):
        state = json.loads(Operations.get_system_snapshot())
        for period in ["15m", "1h", "6h"]:
            self.assertEqual(state[period][-1], state["sample"])
