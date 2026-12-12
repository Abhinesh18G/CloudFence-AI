"""Ambiguity-aware recovery: handles the UNKNOWN state.

Rule: if the outcome is unknown we NEVER re-send the operation. We ask the cloud
"did you create something with this transaction reference?" and record the answer.
"""
import os
from datetime import datetime, timezone

from backend import receipt_generator, transaction_ledger as ledger
from backend.mock_cloud import LookupUnavailable
from database.database import utc_now


def mark_stuck_as_unknown(conn, older_than_seconds: float = None) -> list:
    """NEW/PENDING rows that never finished (crash, lost process) become UNKNOWN."""
    if older_than_seconds is None:
        older_than_seconds = float(os.environ.get("CLOUDFENCE_PENDING_TIMEOUT_SECONDS", "30"))
    now = datetime.now(timezone.utc)
    moved = []
    for r in conn.execute("SELECT id, status, updated_at FROM transactions "
                          "WHERE status IN ('NEW','PENDING')").fetchall():
        age = (now - datetime.fromisoformat(r["updated_at"])).total_seconds()
        if age >= older_than_seconds:
            ledger.transition(conn, r["id"], "UNKNOWN")
            moved.append(r["id"])
    return moved


def reconcile(conn, cloud, tx_id: int) -> dict:
    tx = ledger.get_transaction(conn, tx_id)
    if tx is None:
        return {"tx_id": tx_id, "result": "NOT_FOUND"}
    if tx["status"] != "UNKNOWN":
        return {"tx_id": tx_id, "result": "NOT_UNKNOWN", "status": tx["status"]}
    try:
        found = cloud.lookup(conn, tx["tx_ref"])
    except LookupUnavailable:
        return {"tx_id": tx_id, "result": "STILL_UNKNOWN",
                "reason": "cloud lookup unavailable; will NOT re-execute"}
    if found:
        ledger.transition(conn, tx_id, "CONFIRMED", "UNKNOWN")
        rc = receipt_generator.create_receipt(conn, tx_id, tx["digest"], tx["tx_ref"], tx["agent_id"],
                                              tx["epoch"], found[0], source="reconciliation")
        return {"tx_id": tx_id, "result": "CONFIRMED", "resource_id": found[0],
                "resources_found": len(found), "receipt": rc}
    ledger.transition(conn, tx_id, "FAILED", "UNKNOWN")
    return {"tx_id": tx_id, "result": "FAILED", "reason": "cloud has no record of this tx_ref"}


def reconcile_all(conn, cloud) -> list:
    ids = [r["id"] for r in conn.execute("SELECT id FROM transactions WHERE status='UNKNOWN'")]
    return [reconcile(conn, cloud, i) for i in ids]
