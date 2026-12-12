# Database Design (SQLite; full SQL in `database/schema.sql`)

| Table | Purpose | Key points |
|---|---|---|
| `epochs` | Current epoch per agent | PK agent_id, epoch >= 1 |
| `epoch_events` | History of epoch changes | initial, restore reasons |
| `authorizations` | Single-use tokens | PK nonce; status ISSUED/CONSUMED/REVOKED; bound to agent, digest, epoch; HMAC signature |
| `transactions` | Ledger | **UNIQUE(agent_id, digest)**; status NEW/PENDING/CONFIRMED/FAILED/UNKNOWN; canonical_json, tx_ref, epoch, attempts |
| `attempts` | Audit log of EVERY decision | accepted, blocked, rejected; latency_ms |
| `receipts` | Signed execution receipts | payload + HMAC |
| `mock_cloud_resources` | The simulated external cloud | no uniqueness on purpose |

## Atomicity
`BEGIN IMMEDIATE` takes SQLite's write lock before any check, so only one verification runs at a time; the conditional `UPDATE ... WHERE status='ISSUED'` and the UNIQUE index are extra safety nets. Connections are per-call (never shared between threads); WAL mode and `busy_timeout=30s` let concurrent callers wait instead of failing.

## Limits
SQLite is a single-machine database; for a distributed deployment use DynamoDB transactions (see `aws/dynamodb_design.md`).
