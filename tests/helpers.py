import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from backend.proxy import CloudFenceProxy  # noqa: E402


def make_request(request_id="REQ101", project="A", region="Mumbai", resource="Storage Bucket",
                 account="acc-001"):
    return {"operation": "create_storage_bucket", "request_id": request_id,
            "timestamp": "2026-01-01T10:00:00Z", "trace_id": "trace-" + request_id,
            "account_id": account, "project_id": project, "resource_type": resource, "region": region}


class ProxyTestCase(unittest.TestCase):
    """Gives every test its own fresh temporary database."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.db = os.path.join(self.tmp.name, "test.db")
        self.proxy = CloudFenceProxy(self.db)

    def tearDown(self):
        try:
            self.tmp.cleanup()
        except Exception:
            pass

    def run_tx(self, request, agent="agent-1", epoch=None):
        token = self.proxy.authorize(agent, request)
        return self.proxy.execute(agent, request, token, epoch), token
