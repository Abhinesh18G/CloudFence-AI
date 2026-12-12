# CloudFence AI - Project Overview (v1.0.0)

**Title:** CloudFence: A Schema-Driven Deterministic Transaction Verification and Rollback Protection Framework for Cloud-Based AI Agents.

## In simple words
An AI agent that manages cloud resources can *crash and restore an old checkpoint*. After restoring it forgets what it already did, so it may send the same operation again, this time with a **new request ID**. A normal server thinks it is a new request and runs it twice (two buckets, two payments).

CloudFence sits between the agent and the cloud. It
1. keeps only the parts of a request that change the real world (project, region, ...),
2. turns them into one fixed text (canonical JSON) and hashes it with SHA-256 (the **semantic digest**),
3. remembers digests, execution epochs and used permissions in a database the agent cannot rewind,
4. blocks repeats, and refuses permissions that were already used.

## What is real and what is simulated
| Part | Status |
|---|---|
| Canonicalizer, SHA-256 digest, epochs, HMAC authorization, ledger, recovery | Implemented and unit-tested (stdlib Python + SQLite) |
| AI agent | Simulated (no LLM, no paid API) |
| Cloud provider | Mock cloud stored in SQLite, with failure injection |
| FastAPI and Streamlit | Written; need `pip install` (not executed in the build sandbox, see README) |
| AWS DynamoDB | Optional design + untested adapter |
| Hardware attestation | NOT implemented. Epochs are software-only |

## Modules
`canonicalizer.py`, `digest_generator.py`, `epoch_manager.py`, `authorization.py`, `transaction_ledger.py`, `recovery_manager.py`, `receipt_generator.py`, `mock_cloud.py`, `proxy.py` (glue), `agent_simulator.py`, `api.py`.

## Honest scope statement
CloudFence does **not** give exactly-once execution against arbitrary external services. It gives *at-most-once dispatch per semantic transaction* (per agent), and when the outcome is unknown it stops and reconciles through a transaction-reference lookup. That lookup must be offered by the external service.
