"""Contribution 1: Schema-Driven Semantic Canonicalizer.

Idea: a request has two kinds of fields.
  * EFFECT-BEARING fields  -> change what happens in the real world (project, region ...)
  * TRANSIENT fields       -> only help transport/logging (request_id, timestamp ...)
We keep only effect-bearing fields, normalize them, and write them as canonical JSON.
Two requests that do the same thing therefore give byte-identical canonical JSON.
"""
import json
import re
from decimal import Decimal, InvalidOperation


class CanonicalizationError(Exception):
    """Raised when a request is invalid, incomplete or ambiguous."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code
        self.message = message


# ---- Normalizers: turn many spellings of the same value into one form ----
REGION_ALIASES = {
    "mumbai": "ap-south-1", "ap-south-1": "ap-south-1",
    "hyderabad": "ap-south-2", "ap-south-2": "ap-south-2",
    "singapore": "ap-southeast-1", "ap-southeast-1": "ap-southeast-1",
    "virginia": "us-east-1", "n. virginia": "us-east-1", "us-east-1": "us-east-1",
    "ireland": "eu-west-1", "eu-west-1": "eu-west-1",
}
RESOURCE_ALIASES = {
    "storage bucket": "storage_bucket", "bucket": "storage_bucket",
    "storage_bucket": "storage_bucket", "s3 bucket": "storage_bucket",
    "virtual machine": "virtual_machine", "vm": "virtual_machine",
    "virtual_machine": "virtual_machine",
}


def _norm_id(v):
    return re.sub(r"\s+", "-", str(v).strip().lower())


def _norm_region(v):
    key = str(v).strip().lower()
    if key not in REGION_ALIASES:
        raise CanonicalizationError("UNKNOWN_REGION", f"Unknown region: {v!r}")
    return REGION_ALIASES[key]


def _norm_resource(v):
    key = re.sub(r"\s+", " ", str(v).strip().lower())
    if key not in RESOURCE_ALIASES:
        raise CanonicalizationError("UNKNOWN_RESOURCE_TYPE", f"Unknown resource type: {v!r}")
    return RESOURCE_ALIASES[key]


def _norm_amount(v):
    try:
        d = Decimal(str(v).strip())
    except InvalidOperation:
        raise CanonicalizationError("BAD_AMOUNT", f"Amount is not a number: {v!r}")
    if not d.is_finite() or d <= 0:
        raise CanonicalizationError("BAD_AMOUNT", "Amount must be a positive number")
    return format(d.quantize(Decimal("0.01")), "f")  # e.g. 500, "500.0" -> "500.00"


def _norm_currency(v):
    c = str(v).strip().upper()
    if not re.fullmatch(r"[A-Z]{3}", c):
        raise CanonicalizationError("BAD_CURRENCY", f"Currency must be 3 letters: {v!r}")
    return c


NORMALIZERS = {"id": _norm_id, "region": _norm_region, "resource": _norm_resource,
               "amount": _norm_amount, "currency": _norm_currency}

# ---- Registered, versioned schemas ----
SCHEMAS = {
    "create_storage_bucket": {
        "version": "1.0",
        "effect_fields": {  # field name -> normalizer name
            "account_id": "id", "project_id": "id",
            "resource_type": "resource", "region": "region",
        },
        "transient_fields": ["request_id", "timestamp", "trace_id", "log_metadata", "agent_epoch"],
    },
    "transfer_funds": {
        "version": "1.0",
        "effect_fields": {
            "account_id": "id", "destination_account": "id",
            "amount": "amount", "currency": "currency",
        },
        "transient_fields": ["request_id", "timestamp", "trace_id", "log_metadata", "agent_epoch"],
    },
}


def canonicalize(request: dict) -> dict:
    """Return {'schema','version','operation','effect','canonical_json','request_id'}.

    Raises CanonicalizationError for invalid, incomplete or ambiguous requests.
    """
    if not isinstance(request, dict):
        raise CanonicalizationError("NOT_AN_OBJECT", "Request must be a JSON object")
    op = request.get("operation")
    if not isinstance(op, str) or op not in SCHEMAS:
        raise CanonicalizationError("UNKNOWN_OPERATION", f"No registered schema for operation {op!r}")
    schema = SCHEMAS[op]
    allowed = set(schema["effect_fields"]) | set(schema["transient_fields"]) | {"operation"}

    unknown = sorted(set(request) - allowed)
    if unknown:  # unknown fields are AMBIGUOUS: we cannot tell if they change the effect
        raise CanonicalizationError("UNKNOWN_FIELDS", f"Unregistered fields (ambiguous): {unknown}")

    effect = {}
    for name, norm_name in schema["effect_fields"].items():
        value = request.get(name)
        if value is None or (isinstance(value, str) and not value.strip()):
            raise CanonicalizationError("MISSING_FIELD", f"Missing required field: {name}")
        if isinstance(value, (dict, list, bool)):
            raise CanonicalizationError("BAD_TYPE", f"Field {name} must be a simple value")
        effect[name] = NORMALIZERS[norm_name](value)

    canonical = {"schema": op, "version": schema["version"], "effect": effect}
    # sort_keys + fixed separators + ASCII => identical bytes for identical meaning
    canonical_json = json.dumps(canonical, sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    return {"schema": op, "version": schema["version"], "operation": op, "effect": effect,
            "canonical_json": canonical_json, "request_id": request.get("request_id")}
