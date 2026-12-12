"""Contribution 2: Semantic Effect Digest (SHA-256 of the canonical transaction)."""
import hashlib

from backend.canonicalizer import canonicalize


def compute_digest(canonical_json: str) -> str:
    # .encode("utf-8") turns text into bytes (SHA-256 works on bytes).
    # hexdigest() returns the 256-bit hash as 64 hexadecimal characters.
    return hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()


def fingerprint(request: dict) -> dict:
    """Canonicalize a request and attach its digest."""
    c = canonicalize(request)
    c["digest"] = compute_digest(c["canonical_json"])
    return c


def same_operation(req_a: dict, req_b: dict) -> bool:
    return fingerprint(req_a)["digest"] == fingerprint(req_b)["digest"]
