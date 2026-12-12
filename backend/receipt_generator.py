"""Execution receipts: signed proof that CloudFence recorded a confirmed execution."""
import hashlib
import hmac
import json
import os
import uuid

from database.database import utc_now


def _secret() -> bytes:
    return os.environ.get("CLOUDFENCE_SECRET", "dev-secret-change-me").encode("utf-8")


def _sign(payload_json: str) -> str:
    return hmac.new(_secret(), payload_json.encode("utf-8"), hashlib.sha256).hexdigest()


def create_receipt(conn, tx_id: int, digest: str, tx_ref: str, agent_id: str, epoch: int,
                   resource_id: str, source: str = "direct") -> dict:
    receipt_id = "rcpt-" + uuid.uuid4().hex[:12]
    payload = {"receipt_id": receipt_id, "tx_id": tx_id, "agent_id": agent_id, "digest": digest,
               "tx_ref": tx_ref, "epoch": epoch, "resource_id": resource_id,
               "confirmed_via": source, "issued_at": utc_now()}
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    sig = _sign(payload_json)
    conn.execute("INSERT INTO receipts(receipt_id,tx_id,digest,tx_ref,payload,signature,created_at) "
                 "VALUES (?,?,?,?,?,?,?)",
                 (receipt_id, tx_id, digest, tx_ref, payload_json, sig, utc_now()))
    return {"payload": payload, "signature": sig}


def verify_receipt(receipt: dict) -> bool:
    payload_json = json.dumps(receipt["payload"], sort_keys=True, separators=(",", ":"))
    return hmac.compare_digest(_sign(payload_json), receipt["signature"])
