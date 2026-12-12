import unittest
from tests.helpers import ProxyTestCase, make_request


class TestDuplicates(ProxyTestCase):
    def test_normal_execution_and_receipt(self):  # TEST 8
        res, _ = self.run_tx(make_request("REQ101"))
        self.assertEqual(res["final_decision"], "EXECUTED")
        self.assertEqual(res["tx_status"], "CONFIRMED")
        self.assertIn("receipt", res)
        from backend.receipt_generator import verify_receipt
        self.assertTrue(verify_receipt(res["receipt"]))

    def test_same_tx_different_request_id_blocked(self):  # TEST 1
        self.run_tx(make_request("REQ101"))
        res, _ = self.run_tx(make_request("REQ205"))
        self.assertEqual(res["decision"], "BLOCKED_DUPLICATE")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)

    def test_duplicate_after_checkpoint_restore_blocked(self):  # TEST 2
        self.run_tx(make_request("REQ101"))
        self.proxy.restore_agent("agent-1")
        res, _ = self.run_tx(make_request("REQ205"), epoch=self.proxy.get_epoch("agent-1"))
        self.assertEqual(res["decision"], "BLOCKED_DUPLICATE")
        self.assertEqual(res["existing_epoch"], 1)
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)

    def test_blocked_duplicate_does_not_burn_token(self):
        self.run_tx(make_request("REQ101"))
        res, token = self.run_tx(make_request("REQ205"))
        self.assertEqual(res["decision"], "BLOCKED_DUPLICATE")
        row = [a for a in self.proxy.table("authorizations") if a["nonce"] == token["nonce"]][0]
        self.assertEqual(row["status"], "ISSUED")

    def test_different_project_accepted(self):  # TEST 3
        self.run_tx(make_request("REQ101", project="A"))
        res, _ = self.run_tx(make_request("REQ102", project="B"))
        self.assertEqual(res["final_decision"], "EXECUTED")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 2)

    def test_same_operation_by_different_agents_is_separate(self):
        self.run_tx(make_request("R1"), agent="agent-1")
        res, _ = self.run_tx(make_request("R2"), agent="agent-2")
        self.assertEqual(res["final_decision"], "EXECUTED")

    def test_invalid_request_rejected_before_execution(self):  # TEST 6
        bad = make_request(); del bad["project_id"]
        res = self.proxy.execute("agent-1", bad, None)
        self.assertEqual(res["decision"], "REJECTED_INVALID")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 0)

    def test_failed_execution_can_be_retried_with_new_auth(self):
        self.proxy.cloud.fail_mode = "fail_before"
        res, _ = self.run_tx(make_request("R1"))
        self.assertEqual(res["tx_status"], "FAILED")
        self.proxy.cloud.fail_mode = None
        res2, _ = self.run_tx(make_request("R2"))
        self.assertEqual(res2["decision"], "ACCEPTED_RETRY")
        self.assertEqual(res2["tx_status"], "CONFIRMED")

    def test_illegal_state_transition(self):
        from backend import transaction_ledger as L
        from database.database import get_connection
        res, _ = self.run_tx(make_request())
        c = get_connection(self.db)
        try:
            with self.assertRaises(L.InvalidTransition):
                L.transition(c, res["tx_id"], "PENDING")  # CONFIRMED is terminal
        finally:
            c.close()


if __name__ == "__main__":
    unittest.main()


class TestTransactionReferenceIsolation(unittest.TestCase):
    def test_same_digest_for_different_agents_has_different_tx_refs(self):
        from backend.transaction_ledger import tx_ref_for
        digest = "a" * 64
        self.assertNotEqual(tx_ref_for("agent-1", digest), tx_ref_for("agent-2", digest))
        self.assertEqual(tx_ref_for("agent-1", digest), tx_ref_for("agent-1", digest))
