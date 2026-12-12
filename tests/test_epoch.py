import unittest
from tests.helpers import ProxyTestCase
from backend import epoch_manager
from database.database import get_connection


class TestEpoch(ProxyTestCase):
    def test_initial_epoch_is_one(self):
        self.assertEqual(self.proxy.get_epoch("agent-1"), 1)

    def test_restore_increments(self):
        self.assertEqual(self.proxy.restore_agent("agent-1"), 2)
        self.assertEqual(self.proxy.restore_agent("agent-1"), 3)
        self.assertEqual(self.proxy.get_epoch("agent-1"), 3)

    def test_epoch_is_persistent_across_proxy_instances(self):
        self.proxy.restore_agent("agent-1")
        from backend.proxy import CloudFenceProxy
        self.assertEqual(CloudFenceProxy(self.db).get_epoch("agent-1"), 2)

    def test_old_checkpoint_cannot_lower_epoch(self):
        self.proxy.restore_agent("agent-1"); self.proxy.restore_agent("agent-1")  # epoch 3
        conn = get_connection(self.db)
        try:
            self.assertEqual(epoch_manager.try_overwrite_epoch(conn, "agent-1", 1), 3)
        finally:
            conn.close()
        self.assertEqual(self.proxy.get_epoch("agent-1"), 3)

    def test_agents_have_independent_epochs(self):
        self.proxy.restore_agent("agent-1")
        self.assertEqual(self.proxy.get_epoch("agent-2"), 1)

    def test_stale_epoch_request_rejected(self):
        from tests.helpers import make_request
        self.proxy.restore_agent("agent-1")  # epoch 2
        req = make_request()
        token = self.proxy.authorize("agent-1", req)
        res = self.proxy.execute("agent-1", req, token, agent_epoch=1)
        self.assertEqual(res["decision"], "REJECTED_STALE_EPOCH")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 0)

    def test_future_claimed_epoch_is_rejected(self):
        from tests.helpers import make_request
        req = make_request()
        token = self.proxy.authorize("agent-1", req)
        res = self.proxy.execute("agent-1", req, token, agent_epoch=99)
        self.assertEqual(res["decision"], "REJECTED_EPOCH_MISMATCH")
        self.assertEqual(self.proxy.stats()["cloud_resources"], 0)


if __name__ == "__main__":
    unittest.main()
