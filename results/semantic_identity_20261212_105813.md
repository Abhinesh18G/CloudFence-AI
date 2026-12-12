# CloudFence Semantic Identity and Scope Validation

- Generated (UTC): 2026-12-12T05:28:13.453136+00:00

| Test | Result |
|---|---|
| Normalization equivalence | PASS |
| Changed effect-bearing field | PASS |
| Cross-agent scope | PASS |
| Unknown-field rejection | PASS |

**Overall:** PASS

**Mock resources created:** 5

## Detailed results

```json
{
  "normalization_equivalence": {
    "first_decision": "EXECUTED",
    "retry_decision": "BLOCKED_DUPLICATE",
    "same_digest": true,
    "expected": "first EXECUTED; retry BLOCKED_DUPLICATE; same_digest true",
    "pass": true
  },
  "effect_field_difference": {
    "first_decision": "EXECUTED",
    "second_decision": "EXECUTED",
    "different_digests": true,
    "expected": "both EXECUTED; different digests",
    "pass": true
  },
  "cross_agent_scope": {
    "agent_one_decision": "EXECUTED",
    "agent_two_decision": "EXECUTED",
    "same_digest": true,
    "expected": "both EXECUTED; same digest; separate agent-scoped ledger entries",
    "pass": true
  },
  "unknown_field_rejection": {
    "decision": "REJECTED_INVALID",
    "reason": "UNKNOWN_FIELDS: Unregistered fields (ambiguous): ['unregistered_parameter']",
    "expected": "REJECTED_INVALID with UNKNOWN_FIELDS",
    "pass": true
  },
  "total_mock_resources": 5,
  "all_tests_passed": true
}
```

## Scope

This is a deterministic validation of the current prototype using temporary SQLite and MockCloud; it is not a real cloud-provider test.
