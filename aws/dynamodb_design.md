# DynamoDB Design (optional)

| Table | Partition key | Sort key | Notes |
|---|---|---|---|
| `cloudfence_epochs` | agent_id (S) | - | `UpdateItem ... ADD epoch :one` is atomic |
| `cloudfence_authorizations` | nonce (S) | - | attributes: agent_id, digest, epoch, status, signature |
| `cloudfence_transactions` | agent_id (S) | digest (S) | `attribute_not_exists(digest)` replaces the SQLite UNIQUE constraint |
| `cloudfence_attempts` | agent_id (S) | created_at (N) | audit log |
| `cloudfence_receipts` | receipt_id (S) | - | signed receipts |

**Atomic verify-and-reserve:** one `TransactWriteItems` call containing (1) conditional Update of the authorization (`status = ISSUED AND digest = :d` -> CONSUMED) and (2) conditional Put of the transaction (`attribute_not_exists(digest)`). If either condition fails, nothing is written (`TransactionCanceledException`). See `dynamodb_store.py`.

**Differences from SQLite:** no giving back a token when a duplicate is detected inside the same transaction (you would run the duplicate read first, then the transaction); epoch check should use a condition on the epochs item inside the same transaction for full atomicity; on-demand capacity is simplest for a demo. The adapter is a starting point and has **not been tested** against real AWS.
