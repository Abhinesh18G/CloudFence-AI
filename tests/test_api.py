"""API authentication and transaction-flow tests."""
import importlib
import os
import tempfile
import unittest

try:
    from fastapi.testclient import TestClient
    HAVE = True
except Exception:  # pragma: no cover
    HAVE = False

from tests.helpers import make_request


@unittest.skipUnless(HAVE, "fastapi/httpx not installed")
class TestApi(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        os.environ["CLOUDFENCE_DB"] = os.path.join(self.tmp.name, "api.db")
        os.environ["CLOUDFENCE_API_KEY"] = "test-api-key"
        os.environ["CLOUDFENCE_ADMIN_KEY"] = "test-admin-key"
        import backend.api as api
        importlib.reload(api)
        self.client = TestClient(api.app)
        self.headers = {"X-API-Key": "test-api-key"}
        self.admin_headers = {
            "X-API-Key": "test-api-key",
            "X-Admin-Key": "test-admin-key",
        }

    def tearDown(self):
        self.tmp.cleanup()
        os.environ.pop("CLOUDFENCE_DB", None)
        os.environ.pop("CLOUDFENCE_API_KEY", None)
        os.environ.pop("CLOUDFENCE_ADMIN_KEY", None)

    def test_health_is_public(self):
        self.assertEqual(self.client.get("/health").status_code, 200)

    def test_protected_endpoint_requires_api_key(self):
        self.assertEqual(self.client.get("/stats").status_code, 401)
        self.assertEqual(
            self.client.get("/stats", headers={"X-API-Key": "wrong"}).status_code,
            401,
        )
        self.assertEqual(self.client.get("/stats", headers=self.headers).status_code, 200)

    def test_admin_endpoint_requires_separate_admin_key(self):
        response = self.client.post(
            "/admin/fail-mode",
            json={"fail_mode": "fail_before", "lookup_down": False},
            headers=self.headers,
        )
        self.assertEqual(response.status_code, 403)
        response = self.client.post(
            "/admin/fail-mode",
            json={"fail_mode": "fail_before", "lookup_down": False},
            headers=self.admin_headers,
        )
        self.assertEqual(response.status_code, 200)

    def test_admin_reset_requires_both_keys(self):
        self.assertEqual(self.client.post("/admin/reset").status_code, 401)
        self.assertEqual(
            self.client.post("/admin/reset", headers=self.headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/admin/reset", headers=self.admin_headers).status_code,
            200,
        )

    def test_restore_requires_admin_key(self):
        self.assertEqual(
            self.client.post("/agents/a1/restore", headers=self.headers).status_code,
            403,
        )
        self.assertEqual(
            self.client.post("/agents/a1/restore", headers=self.admin_headers).status_code,
            200,
        )


    def test_oversized_request_body_is_rejected(self):
        from backend.api import MAX_REQUEST_BODY_BYTES
        response = self.client.post(
            "/canonicalize",
            content=b" " * (MAX_REQUEST_BODY_BYTES + 1),
            headers={**self.headers, "Content-Type": "application/json"},
        )
        self.assertEqual(response.status_code, 413)

    def test_agent_id_must_be_nonempty_and_bounded(self):
        req = make_request("REQ-LIMIT")
        empty = self.client.post(
            "/authorize", json={"agent_id": "   ", "request": req}, headers=self.headers
        )
        too_long = self.client.post(
            "/authorize", json={"agent_id": "a" * 129, "request": req}, headers=self.headers
        )
        self.assertEqual(empty.status_code, 422)
        self.assertEqual(too_long.status_code, 422)

    def test_invalid_epoch_and_recovery_window_are_rejected(self):
        req = make_request("REQ-EPOCH-LIMIT")
        bad_epoch = self.client.post(
            "/execute",
            json={"agent_id": "a1", "request": req, "agent_epoch": 0},
            headers=self.headers,
        )
        bad_window = self.client.post(
            "/recovery/run?older_than_seconds=-1", headers=self.admin_headers
        )
        self.assertEqual(bad_epoch.status_code, 422)
        self.assertEqual(bad_window.status_code, 422)

    def test_flow(self):
        req = make_request("REQ101")
        tok_response = self.client.post(
            "/authorize", json={"agent_id": "a1", "request": req}, headers=self.headers
        )
        self.assertEqual(tok_response.status_code, 200)
        tok = tok_response.json()
        r = self.client.post(
            "/execute",
            json={"agent_id": "a1", "request": req, "authorization": tok},
            headers=self.headers,
        ).json()
        self.assertEqual(r["final_decision"], "EXECUTED")
        req2 = make_request("REQ205")
        tok2 = self.client.post(
            "/authorize", json={"agent_id": "a1", "request": req2}, headers=self.headers
        ).json()
        r2 = self.client.post(
            "/execute",
            json={"agent_id": "a1", "request": req2, "authorization": tok2},
            headers=self.headers,
        ).json()
        self.assertEqual(r2["decision"], "BLOCKED_DUPLICATE")
        self.assertEqual(self.client.get("/stats", headers=self.headers).json()["cloud_resources"], 1)

    def test_invalid_request_422_on_authorize(self):
        bad = make_request()
        del bad["region"]
        response = self.client.post(
            "/authorize", json={"agent_id": "a1", "request": bad}, headers=self.headers
        )
        self.assertEqual(response.status_code, 422)


if __name__ == "__main__":
    unittest.main()
