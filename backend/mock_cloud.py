"""Mock cloud provider (simulates the EXTERNAL service CloudFence protects).

It is deliberately naive: it has no duplicate protection, so calling create() twice
creates two resources. That lets us show the problem and CloudFence's fix.
It offers a lookup-by-transaction-reference API, used for reconciliation.
Failure injection:
  fail_mode = "lose_response" -> resource IS created, but the caller gets a timeout
  fail_mode = "fail_before"   -> nothing is created, caller gets an error
  lookup_down = True          -> lookup API is unavailable (reconciliation cannot decide)
"""
import json
import uuid

from database.database import utc_now


class CloudError(Exception):
    """The cloud definitively refused/failed the operation (nothing was created)."""


class LookupUnavailable(Exception):
    """The reconciliation lookup could not be answered."""


class MockCloud:
    def __init__(self):
        self.fail_mode = None      # None | "lose_response" | "fail_before"
        self.lookup_down = False

    def create(self, conn, params: dict, tx_ref: str = None, request_id: str = None) -> str:
        if self.fail_mode == "fail_before":
            raise CloudError("mock cloud: internal error, nothing created")
        resource_id = "res-" + uuid.uuid4().hex[:12]
        conn.execute(
            "INSERT INTO mock_cloud_resources(resource_id,tx_ref,request_id,params,created_at) "
            "VALUES (?,?,?,?,?)",
            (resource_id, tx_ref, request_id, json.dumps(params, sort_keys=True), utc_now()))
        if self.fail_mode == "lose_response":
            raise TimeoutError("mock cloud: response lost (the operation may have succeeded!)")
        return resource_id

    def lookup(self, conn, tx_ref: str):
        """Return the list of resource_ids created under this transaction reference."""
        if self.lookup_down:
            raise LookupUnavailable("mock cloud lookup API is down")
        rows = conn.execute("SELECT resource_id FROM mock_cloud_resources WHERE tx_ref=?",
                            (tx_ref,)).fetchall()
        return [r["resource_id"] for r in rows]

    @staticmethod
    def count_all(conn) -> int:
        return conn.execute("SELECT COUNT(*) AS c FROM mock_cloud_resources").fetchone()["c"]
