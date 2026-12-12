# CloudFence UNKNOWN-State Recovery Validation

- Generated (UTC): 2026-12-12T05:36:36.880514+00:00
- Trials per scenario: 20

| Scenario | Passed | Failed | Resources created |
|---|---:|---:|---:|
| lost response; cloud resource exists | 20/20 | 0 | 20 |
| lost response; cloud resource absent | 20/20 | 0 | 20 |
| lookup unavailable, then restored | 20/20 | 0 | 20 |
| crash after reservation; no cloud effect | 20/20 | 0 | 0 |

**Overall: PASS**

## Limitations

- Uses temporary SQLite databases and the project's MockCloud.
- The absent-resource case deliberately deletes the mock resource to simulate a negative lookup.
- The crash case simulates a persisted PENDING ledger entry without invoking a real process crash.
- This validates prototype recovery logic, not the consistency or availability of a real cloud provider's lookup API.
