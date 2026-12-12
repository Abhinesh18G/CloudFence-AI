# Architecture

Diagrams: `diagrams/architecture.png`, `diagrams/sequence.png`, `diagrams/workflow.png`.

| Component | File | Job |
|---|---|---|
| User / AI Agent Simulator | `backend/agent_simulator.py` | Makes requests, keeps a checkpoint, can crash and restore |
| Cloud API | `backend/api.py` | FastAPI endpoints + Swagger UI |
| CloudFence Proxy | `backend/proxy.py` | Orchestrates every step below |
| Schema Canonicalizer | `backend/canonicalizer.py` | Validates, drops transient fields, normalizes, canonical JSON |
| Digest Generator | `backend/digest_generator.py` | SHA-256 of canonical JSON |
| Epoch Manager | `backend/epoch_manager.py` | Persistent epoch outside the agent |
| Authorization Verifier | `backend/authorization.py` | HMAC token, nonce, single use, bound to digest + epoch |
| Transaction Ledger | `backend/transaction_ledger.py` | Atomic verify-and-reserve, state machine |
| Mock Cloud | `backend/mock_cloud.py` | External service with failure injection and tx_ref lookup |
| Receipt Generator | `backend/receipt_generator.py` | HMAC-signed execution receipt |
| Recovery Manager | `backend/recovery_manager.py` | UNKNOWN detection and reconciliation |
| Dashboard | `dashboard/app.py` | Streamlit monitoring |

## Data flow
Agent -> `/authorize` (token) -> `/execute` -> canonicalize -> digest -> [BEGIN IMMEDIATE: epoch, token, ledger] -> NEW: mock cloud -> receipt -> dashboard; duplicate/replay: BLOCK and log.

## Rollback simulation
`SimulatedAgent.save_checkpoint()` copies its state. `crash_and_restore()` calls `restore_agent` (epoch +1 in the database) and then overwrites the agent's state with the old copy. The agent is rewound; the database is not.
