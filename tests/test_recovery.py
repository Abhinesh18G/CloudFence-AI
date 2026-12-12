import unittest
from tests.helpers import ProxyTestCase, make_request


class TestRecovery(ProxyTestCase):
    def test_lost_response_gives_unknown_then_reconcile(self):  # TEST 7
        self.proxy.cloud.fail_mode = "lose_response"
        res, _ = self.run_tx(make_request("REQ101"))
        self.assertEqual(res["tx_status"], "UNKNOWN")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)  # it DID execute

        # Agent retries with a new request id: must NOT be re-executed
        self.proxy.cloud.fail_mode = None
        res2, _ = self.run_tx(make_request("REQ205"))
        self.assertEqual(res2["decision"], "BLOCKED_UNKNOWN_OUTCOME")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)

        # Reconciliation resolves the truth
        rec = self.proxy.reconcile(res["tx_id"])
        self.assertEqual(rec["result"], "CONFIRMED")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)
        self.assertEqual(self.proxy.stats()["confirmed"], 1)

    def test_reconcile_unknown_that_never_executed_becomes_failed(self):
        self.proxy.cloud.fail_mode = "lose_response"
        res, _ = self.run_tx(make_request("REQ1"))
        self.proxy.cloud.fail_mode = None
        # Simulate that the cloud has no record (e.g. op never reached it)
        from database.database import get_connection
        c = get_connection(self.db); c.execute("DELETE FROM mock_cloud_resources"); c.close()
        self.assertEqual(self.proxy.reconcile(res["tx_id"])["result"], "FAILED")

    def test_lookup_down_stays_unknown_and_never_reexecutes(self):
        self.proxy.cloud.fail_mode = "lose_response"
        res, _ = self.run_tx(make_request("REQ1"))
        self.proxy.cloud.fail_mode = None
        self.proxy.cloud.lookup_down = True
        self.assertEqual(self.proxy.reconcile(res["tx_id"])["result"], "STILL_UNKNOWN")
        self.assertEqual(self.proxy.stats()["unknown"], 1)
        self.assertEqual(self.proxy.stats()["cloud_resources"], 1)

    def test_crash_leaves_pending_then_recovery_marks_unknown(self):
        # Simulate a crash: reserve the transaction but never complete it
        from backend import transaction_ledger as L
        from backend.digest_generator import fingerprint
        from database.database import get_connection
        req = make_request("REQ1")
        token = self.proxy.authorize("agent-1", req)
        canon = fingerprint(req)
        c = get_connection(self.db)
        r = L.verify_and_reserve(c, "agent-1", "REQ1", canon, canon["digest"], token)
        L.transition(c, r["tx_id"], "PENDING"); c.close()
        out = self.proxy.recover(older_than_seconds=0)
        self.assertEqual(out["marked_unknown"], [r["tx_id"]])
        self.assertEqual(out["reconciled"][0]["result"], "FAILED")  # cloud never saw it

    def test_reconcile_non_unknown_is_noop(self):
        res, _ = self.run_tx(make_request())
        self.assertEqual(self.proxy.reconcile(res["tx_id"])["result"], "NOT_UNKNOWN")


if __name__ == "__main__":
    unittest.main()
