import unittest
from tests.helpers import ProxyTestCase, make_request


class TestAuthorization(ProxyTestCase):
    def test_token_is_single_use(self):  # TEST 4
        req = make_request("REQ1", project="A")
        res, token = self.run_tx(req)
        self.assertEqual(res["final_decision"], "EXECUTED")
        # Replay the SAME token for a DIFFERENT operation
        other = make_request("REQ2", project="B")
        res2 = self.proxy.execute("agent-1", other, token)
        self.assertEqual(res2["decision"], "REJECTED_AUTH")
        self.assertEqual(res2["reason"], "AUTH_CONSUMED")

    def test_consumed_token_not_valid_after_restore(self):
        req = make_request("REQ1")
        res, token = self.run_tx(req)
        self.proxy.restore_agent("agent-1")  # the checkpoint still holds the old token
        res2 = self.proxy.execute("agent-1", req, token)
        self.assertEqual(res2["decision"], "REJECTED_AUTH")
        self.assertEqual(res2["reason"], "AUTH_CONSUMED")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)

    def test_token_bound_to_digest(self):
        token = self.proxy.authorize("agent-1", make_request(project="A"))
        res = self.proxy.execute("agent-1", make_request(project="B"), token)
        self.assertEqual(res["reason"], "AUTH_DIGEST_MISMATCH")

    def test_token_bound_to_agent(self):
        req = make_request()
        token = self.proxy.authorize("agent-1", req)
        res = self.proxy.execute("agent-2", req, token)
        self.assertEqual(res["reason"], "AUTH_AGENT_MISMATCH")

    def test_forged_signature_rejected(self):
        req = make_request()
        token = dict(self.proxy.authorize("agent-1", req)); token["signature"] = "0" * 64
        self.assertEqual(self.proxy.execute("agent-1", req, token)["reason"], "AUTH_INVALID_SIGNATURE")

    def test_missing_and_unknown_token(self):
        req = make_request()
        self.assertEqual(self.proxy.execute("agent-1", req, None)["reason"], "AUTH_MISSING")
        self.assertEqual(self.proxy.execute("agent-1", req, {"nonce": "zzz", "signature": "x"})["reason"],
                         "AUTH_UNKNOWN")

    def test_unused_token_expires_on_restore(self):
        req = make_request()
        token = self.proxy.authorize("agent-1", req)
        self.proxy.restore_agent("agent-1")
        self.assertEqual(self.proxy.execute("agent-1", req, token)["reason"], "AUTH_EPOCH_MISMATCH")


if __name__ == "__main__":
    unittest.main()
