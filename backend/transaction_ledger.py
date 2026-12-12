"""Contribution 5 (+4,3 glue): Atomic Transaction Ledger.

verify_and_reserve() does ALL of these inside ONE database transaction (BEGIN IMMEDIATE):
   1. epoch check  2. authorization check + consume  3. duplicate check  4. insert row
Because SQLite lets only ONE writer hold BEGIN IMMEDIATE at a time, and because
UNIQUE(agent_id, digest) exists, two simultaneous identical requests cannot both win.

States:  NEW -> PENDING -> CONFIRMED | FAILED | UNKNOWN ;  UNKNOWN -> CONFIRMED | FAILED
         FAILED -> NEW (a retry, only with a fresh valid authorization)
UNKNOWN = we sent the operation but never learned the outcome (e.g. response lost).
          It might have succeeded, so we must NOT blindly repeat it; we reconcile first.
"""
import hashlib
import sqlite3

from backend import authorization, epoch_manager
from database.database import utc_now

STATES = ("NEW", "PENDING", "CONFIRMED", "FAILED", "UNKNOWN")
ALLOWED_TRANSITIONS = {
    "NEW": {"PENDING", "UNKNOWN", "FAILED"},
    "PENDING": {"CONFIRMED", "FAILED", "UNKNOWN"},
    "UNKNOWN": {"CONFIRMED", "FAILED"},
    "FAILED": {"NEW"},          # retry after definite failure
    "CONFIRMED": set(),         # terminal
}


class InvalidTransition(Exception):
    pass


def tx_ref_for(agent_id: str, digest: str) -> str:
    """Return a stable, agent-scoped reference for cloud lookup/reconciliation.

    The same semantic digest belonging to two different agents must not produce
    the same external reference, otherwise reconciliation can cross agent
    boundaries. Hashing the namespace avoids exposing the raw agent identifier.
    """
    material = f"{agent_id}\0{digest}".encode("utf-8")
    return "cf-" + hashlib.sha256(material).hexdigest()[:32]


def transition(conn, tx_id: int, new_status: str, expected_old: str = None) -> str:
    row = conn.execute("SELECT status FROM transactions WHERE id=?", (tx_id,)).fetchone()
    if row is None:
        raise InvalidTransition(f"transaction {tx_id} does not exist")
    old = row["status"]
    if expected_old and old != expected_old:
        raise InvalidTransition(f"expected {expected_old} but found {old}")
    if new_status not in ALLOWED_TRANSITIONS.get(old, set()):
        raise InvalidTransition(f"{old} -> {new_status} is not allowed")
    # Compare-and-set: only update if status is still what we read.
    cur = conn.execute("UPDATE transactions SET status=?, updated_at=? WHERE id=? AND status=?",
                       (new_status, utc_now(), tx_id, old))
    if cur.rowcount != 1:
        raise InvalidTransition(f"{old} -> {new_status} lost a race")
    return old


def verify_and_reserve(conn, agent_id: str, request_id, canon: dict, digest: str,
                       token, claimed_epoch=None) -> dict:
    conn.execute("BEGIN IMMEDIATE")
    try:
        current_epoch = epoch_manager.get_epoch(conn, agent_id)

        # 1. Stale checkpoint? (agent still believes it is in an older epoch)
        if claimed_epoch is not None and claimed_epoch != current_epoch:
            conn.execute("COMMIT")
            decision = "REJECTED_STALE_EPOCH" if claimed_epoch < current_epoch \
                else "REJECTED_EPOCH_MISMATCH"
            return {"accepted": False, "decision": decision, "epoch": current_epoch,
                    "reason": f"agent claims epoch {claimed_epoch} but current epoch is "
                              f"{current_epoch}; re-synchronise with the authoritative epoch"}

        existing = conn.execute("SELECT * FROM transactions WHERE agent_id=? AND digest=?",
                                (agent_id, digest)).fetchone()

        # 2. Authorization (checked BEFORE duplicates so consumed tokens are always reported)
        ok, code = authorization.check_and_consume(conn, token, agent_id, digest, current_epoch)
        if not ok:
            conn.execute("ROLLBACK")
            return {"accepted": False, "decision": "REJECTED_AUTH", "epoch": current_epoch,
                    "reason": code}

        # 3. Duplicate / in-flight / unknown / failed-retry logic
        if existing is not None:
            st = existing["status"]
            if st == "FAILED":  # definite failure earlier -> allow a retry with this fresh auth
                transition(conn, existing["id"], "NEW", "FAILED")
                conn.execute("UPDATE transactions SET attempts=attempts+1, epoch=? WHERE id=?",
                             (current_epoch, existing["id"]))
                conn.execute("COMMIT")
                return {"accepted": True, "decision": "ACCEPTED_RETRY", "tx_id": existing["id"],
                        "tx_ref": existing["tx_ref"], "epoch": current_epoch}
            # authorization was just consumed above; give it back, a blocked request must not burn it
            conn.execute("UPDATE authorizations SET status='ISSUED', consumed_at=NULL WHERE nonce=?",
                         (token["nonce"],))
            conn.execute("COMMIT")
            decision = "BLOCKED_UNKNOWN_OUTCOME" if st in ("UNKNOWN", "PENDING", "NEW") \
                else "BLOCKED_DUPLICATE"
            return {"accepted": False, "decision": decision, "epoch": current_epoch,
                    "existing_tx_id": existing["id"], "existing_status": st,
                    "existing_epoch": existing["epoch"],
                    "original_request_id": existing["first_request_id"],
                    "reason": f"same effect already recorded (status {st}) in epoch {existing['epoch']}"}

        # 4. Brand-new operation: insert the ledger row (UNIQUE constraint is the last guard)
        now = utc_now()
        try:
            cur = conn.execute(
                "INSERT INTO transactions(agent_id,digest,schema_name,schema_version,canonical_json,"
                "status,epoch,first_request_id,tx_ref,created_at,updated_at) "
                "VALUES (?,?,?,?,?, 'NEW', ?,?,?,?,?)",
                (agent_id, digest, canon["schema"], canon["version"], canon["canonical_json"],
                 current_epoch, request_id, tx_ref_for(agent_id, digest), now, now))
        except sqlite3.IntegrityError:
            conn.execute("ROLLBACK")
            return {"accepted": False, "decision": "BLOCKED_DUPLICATE", "epoch": current_epoch,
                    "reason": "UNIQUE constraint: same effect already recorded"}
        conn.execute("COMMIT")
        return {"accepted": True, "decision": "ACCEPTED", "tx_id": cur.lastrowid,
                "tx_ref": tx_ref_for(agent_id, digest), "epoch": current_epoch}
    except Exception:
        try:
            conn.execute("ROLLBACK")
        except sqlite3.OperationalError:
            pass  # no transaction active
        raise


def log_attempt(conn, agent_id, request_id, digest, epoch, decision, reason, latency_ms):
    conn.execute("INSERT INTO attempts(agent_id,request_id,digest,epoch,decision,reason,latency_ms,"
                 "created_at) VALUES (?,?,?,?,?,?,?,?)",
                 (agent_id, request_id, digest, epoch, decision, reason, latency_ms, utc_now()))


def get_transaction(conn, tx_id: int):
    row = conn.execute("SELECT * FROM transactions WHERE id=?", (tx_id,)).fetchone()
    return dict(row) if row else None
