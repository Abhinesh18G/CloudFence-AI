"""Contribution 4 (part): single-use authorization tokens.

A token is bound to: agent identity + transaction digest + epoch + random nonce,
and signed with HMAC-SHA256. The nonce status is stored in the DB (outside the agent),
so restoring a checkpoint that still holds the token cannot make it valid again.
"""
import hashlib
import hmac
import os
import secrets

from database.database import utc_now


def _secret() -> bytes:
    return os.environ.get("CLOUDFENCE_SECRET", "dev-secret-change-me").encode("utf-8")


def sign(agent_id: str, digest: str, nonce: str, epoch: int) -> str:
    msg = f"{agent_id}|{digest}|{nonce}|{epoch}".encode("utf-8")
    return hmac.new(_secret(), msg, hashlib.sha256).hexdigest()


def issue(conn, agent_id: str, digest: str, epoch: int) -> dict:
    nonce = secrets.token_hex(16)
    sig = sign(agent_id, digest, nonce, epoch)
    conn.execute(
        "INSERT INTO authorizations(nonce,agent_id,digest,epoch,status,signature,issued_at) "
        "VALUES (?,?,?,?, 'ISSUED', ?, ?)", (nonce, agent_id, digest, epoch, sig, utc_now()))
    return {"nonce": nonce, "agent_id": agent_id, "digest": digest, "epoch": epoch, "signature": sig}


def check_and_consume(conn, token, agent_id: str, digest: str, current_epoch: int):
    """Validate the token and mark it CONSUMED. MUST be called inside an open DB transaction.
    Returns (ok, reason_code)."""
    if not isinstance(token, dict) or not token.get("nonce"):
        return False, "AUTH_MISSING"
    nonce = token["nonce"]
    row = conn.execute("SELECT * FROM authorizations WHERE nonce=?", (nonce,)).fetchone()
    if row is None:
        return False, "AUTH_UNKNOWN"
    expected = sign(row["agent_id"], row["digest"], nonce, row["epoch"])
    if not hmac.compare_digest(expected, str(token.get("signature", ""))) or \
            not hmac.compare_digest(expected, row["signature"]):
        return False, "AUTH_INVALID_SIGNATURE"
    if row["status"] == "CONSUMED":
        return False, "AUTH_CONSUMED"
    if row["status"] != "ISSUED":
        return False, "AUTH_REVOKED"
    if row["agent_id"] != agent_id:
        return False, "AUTH_AGENT_MISMATCH"
    if row["digest"] != digest:
        return False, "AUTH_DIGEST_MISMATCH"
    if row["epoch"] != current_epoch:
        return False, "AUTH_EPOCH_MISMATCH"
    # Conditional UPDATE = atomic compare-and-set: only one caller can flip ISSUED -> CONSUMED.
    cur = conn.execute("UPDATE authorizations SET status='CONSUMED', consumed_at=? "
                       "WHERE nonce=? AND status='ISSUED'", (utc_now(), nonce))
    if cur.rowcount != 1:
        return False, "AUTH_CONSUMED"
    return True, "OK"
