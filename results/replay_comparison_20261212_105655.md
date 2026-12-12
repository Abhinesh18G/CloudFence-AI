# CloudFence Comparative Replay Strategy Experiment

- Generated (UTC): 2026-12-12T05:26:55.590589+00:00
- Trials per scenario: 100
- Provider: project MockCloud (SQLite simulation)

| Scenario | Request-ID resources | Stable-key resources | CloudFence resources |
|---|---:|---:|---:|
| Same operation, different request IDs, idempotency key preserved | 200 | 100 | 100 |
| Same operation after restore, idempotency key regenerated | 200 | 200 | 100 |
| Different operation payload, same idempotency key | 200 | 100 | 200 |

## Detailed results

### Same operation, different request IDs, idempotency key preserved

```json
{
  "request_id_dedup": {
    "executed_calls": 200,
    "blocked_calls": 0,
    "conflicts": 0,
    "resources_created": 200
  },
  "stable_idempotency_key": {
    "executed_calls": 100,
    "blocked_calls": 100,
    "conflicts": 0,
    "resources_created": 100
  },
  "cloudfence": {
    "executed_calls": 100,
    "blocked_calls": 100,
    "conflicts": 0,
    "rejected_calls": 0,
    "resources_created": 100
  }
}
```

### Same operation after restore, idempotency key regenerated

```json
{
  "request_id_dedup": {
    "executed_calls": 200,
    "blocked_calls": 0,
    "conflicts": 0,
    "resources_created": 200
  },
  "stable_idempotency_key": {
    "executed_calls": 200,
    "blocked_calls": 0,
    "conflicts": 0,
    "resources_created": 200
  },
  "cloudfence": {
    "executed_calls": 100,
    "blocked_calls": 100,
    "conflicts": 0,
    "rejected_calls": 0,
    "resources_created": 100
  }
}
```

### Different operation payload, same idempotency key

```json
{
  "request_id_dedup": {
    "executed_calls": 200,
    "blocked_calls": 0,
    "conflicts": 0,
    "resources_created": 200
  },
  "stable_idempotency_key": {
    "executed_calls": 100,
    "blocked_calls": 0,
    "conflicts": 100,
    "resources_created": 100
  },
  "cloudfence": {
    "executed_calls": 200,
    "blocked_calls": 0,
    "conflicts": 0,
    "rejected_calls": 0,
    "resources_created": 200
  }
}
```

## Interpretation and limitations

- A preserved idempotency key should prevent a duplicate in the modeled provider.
- A regenerated idempotency key does not identify the earlier request in a key-only provider.
- CloudFence compares canonical effect fields and scopes uniqueness by agent ID.
- Reusing a provider idempotency key with a different payload is modeled as a conflict.
- These results apply to this mock provider and prototype implementation only; they do not establish behavior for every cloud API.
- The CloudFence retry is re-authorized at the restored authoritative epoch so the test isolates semantic deduplication rather than stale-epoch rejection.
