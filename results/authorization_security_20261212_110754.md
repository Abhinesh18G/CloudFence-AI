# CloudFence Authorization Security Validation

- Generated (UTC): 2026-12-12T05:37:54.886941+00:00
- Trials per case: 20

| Authorization test | Expected rejection | Passed | Failed |
|---|---|---:|---:|
| consumed_token_replay | `AUTH_CONSUMED` | 20/20 | 0 |
| wrong_agent | `AUTH_AGENT_MISMATCH` | 20/20 | 0 |
| wrong_digest | `AUTH_DIGEST_MISMATCH` | 20/20 | 0 |
| forged_signature | `AUTH_INVALID_SIGNATURE` | 20/20 | 0 |
| missing_token | `AUTH_MISSING` | 20/20 | 0 |
| unknown_nonce | `AUTH_UNKNOWN` | 20/20 | 0 |
| stale_epoch_token | `AUTH_EPOCH_MISMATCH` | 20/20 | 0 |

**Overall: PASS**

## Limitations

- Uses the existing authorization implementation and temporary SQLite databases.
- Uses the project's MockCloud; no real cloud provider is contacted.
- Validates the listed token misuse cases, not a formal cryptographic audit.
- The HMAC secret is taken from the current process environment; secret values are not written to the report.
