"""CloudFence proxy: ties every module together (the heart of the system).

Flow: canonicalize -> SHA-256 digest -> epoch + authorization + ledger (atomic)
      -> (if new) mock cloud -> receipt.
"""
import time

from backend import (authorization, epoch_manager, receipt_generator, recovery_manager,
                     transaction_ledger as ledger)
from backend.canonicalizer import CanonicalizationError
from backend.digest_generator import fingerprint
from backend.mock_cloud import CloudError, MockCloud
from database import database


class CloudFenceProxy:
    def __init__(self, db_path: str = None, cloud: MockCloud = None):
        self.db_path = db_path
        self.cloud = cloud or MockCloud()
        database.init_db(db_path)

    def _conn(self):
        return database.get_connection(self.db_path)

    # ---------- epochs ----------
    def get_epoch(self, agent_id: str) -> int:
        c = self._conn()
        try:
            return epoch_manager.get_epoch(c, agent_id)
        finally:
            c.close()

    def restore_agent(self, agent_id: str, reason: str = "checkpoint_restore") -> int:
        c = self._conn()
        try:
            epoch_manager.get_epoch(c, agent_id)
            return epoch_manager.register_restore(c, agent_id, reason)
        finally:
            c.close()

    # ---------- authorization (simulates the user/policy approving an operation) ----------
    def authorize(self, agent_id: str, request: dict) -> dict:
        canon = fingerprint(request)  # raises CanonicalizationError if invalid
        c = self._conn()
        try:
            epoch = epoch_manager.get_epoch(c, agent_id)
            token = authorization.issue(c, agent_id, canon["digest"], epoch)
            token["digest"] = canon["digest"]
            return token
        finally:
            c.close()

    # ---------- the main entry point ----------
    def execute(self, agent_id: str, request: dict, token: dict, agent_epoch: int = None) -> dict:
        t0 = time.perf_counter()
        c = self._conn()
        request_id = request.get("request_id") if isinstance(request, dict) else None
        try:
            try:
                canon = fingerprint(request)
            except CanonicalizationError as e:
                lat = (time.perf_counter() - t0) * 1000
                ledger.log_attempt(c, agent_id, request_id, None, None, "REJECTED_INVALID",
                                   f"{e.code}: {e.message}", lat)
                return {"decision": "REJECTED_INVALID", "reason": f"{e.code}: {e.message}",
                        "verification_latency_ms": lat}
            digest = canon["digest"]
            res = ledger.verify_and_reserve(c, agent_id, request_id, canon, digest, token, agent_epoch)
            verify_ms = (time.perf_counter() - t0) * 1000
            out = dict(res)
            out.update({"digest": digest, "canonical_json": canon["canonical_json"],
                        "verification_latency_ms": verify_ms, "request_id": request_id})
            if not res["accepted"]:
                ledger.log_attempt(c, agent_id, request_id, digest, res.get("epoch"),
                                   res["decision"], res.get("reason"), verify_ms)
                return out

            tx_id = res["tx_id"]
            ledger.transition(c, tx_id, "PENDING", "NEW")  # committed BEFORE we call the cloud
            try:
                rid = self.cloud.create(c, canon["effect"], res["tx_ref"], request_id)
                ledger.transition(c, tx_id, "CONFIRMED", "PENDING")
                out["receipt"] = receipt_generator.create_receipt(
                    c, tx_id, digest, res["tx_ref"], agent_id, res["epoch"], rid)
                out.update({"final_decision": "EXECUTED", "tx_status": "CONFIRMED", "resource_id": rid})
            except TimeoutError:
                ledger.transition(c, tx_id, "UNKNOWN", "PENDING")
                out.update({"final_decision": "OUTCOME_UNKNOWN", "tx_status": "UNKNOWN",
                            "note": "response lost; run reconciliation, do NOT re-send"})
            except CloudError as e:
                ledger.transition(c, tx_id, "FAILED", "PENDING")
                out.update({"final_decision": "EXECUTION_FAILED", "tx_status": "FAILED",
                            "note": str(e)})
            ledger.log_attempt(c, agent_id, request_id, digest, res["epoch"],
                               out["final_decision"], out.get("note"), verify_ms)
            return out
        finally:
            c.close()

    # ---------- recovery ----------
    def reconcile(self, tx_id: int) -> dict:
        c = self._conn()
        try:
            return recovery_manager.reconcile(c, self.cloud, tx_id)
        finally:
            c.close()

    def recover(self, older_than_seconds: float = None) -> dict:
        c = self._conn()
        try:
            moved = recovery_manager.mark_stuck_as_unknown(c, older_than_seconds)
            return {"marked_unknown": moved, "reconciled": recovery_manager.reconcile_all(c, self.cloud)}
        finally:
            c.close()

    # ---------- read helpers (used by API and dashboard) ----------
    def table(self, name: str, limit: int = 500) -> list:
        allowed = {"transactions", "attempts", "authorizations", "receipts", "epochs",
                   "epoch_events", "mock_cloud_resources"}
        if name not in allowed:
            raise ValueError("unknown table")
        c = self._conn()
        try:
            return [dict(r) for r in c.execute(f"SELECT * FROM {name} ORDER BY rowid DESC LIMIT ?",
                                               (limit,)).fetchall()]
        finally:
            c.close()

    def stats(self) -> dict:
        c = self._conn()
        try:
            q = lambda s: c.execute(s).fetchone()[0]
            per_digest_dupes = q("SELECT COUNT(*) FROM (SELECT tx_ref FROM mock_cloud_resources "
                                 "GROUP BY tx_ref HAVING COUNT(*)>1)")
            return {
                "transactions": q("SELECT COUNT(*) FROM transactions"),
                "confirmed": q("SELECT COUNT(*) FROM transactions WHERE status='CONFIRMED'"),
                "unknown": q("SELECT COUNT(*) FROM transactions WHERE status='UNKNOWN'"),
                "failed": q("SELECT COUNT(*) FROM transactions WHERE status='FAILED'"),
                "blocked": q("SELECT COUNT(*) FROM attempts WHERE decision LIKE 'BLOCKED%'"),
                "rejected": q("SELECT COUNT(*) FROM attempts WHERE decision LIKE 'REJECTED%'"),
                "cloud_resources": q("SELECT COUNT(*) FROM mock_cloud_resources"),
                "duplicate_cloud_executions": per_digest_dupes,
            }
        finally:
            c.close()
