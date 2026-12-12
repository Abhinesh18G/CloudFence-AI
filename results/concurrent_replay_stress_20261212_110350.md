# CloudFence Concurrent Replay Stress Experiment

- Generated (UTC): 2026-12-12T05:33:50.132457+00:00
- Trials per level: 10

| Concurrent requests | Passed trials | Executions | Duplicate blocks | Cloud resources |
|---:|---:|---:|---:|---:|
| 2 | 10/10 | 10 | 10 | 10 |
| 8 | 10/10 | 10 | 70 | 10 |
| 16 | 10/10 | 10 | 150 | 10 |
| 32 | 10/10 | 10 | 310 | 10 |

**Overall result: PASS**

## Trial details

| Concurrency | Trial | Executed | Duplicate blocks | Resources | Errors | Result |
|---:|---:|---:|---:|---:|---:|---|
| 2 | 1 | 1 | 1 | 1 | 0 | PASS |
| 2 | 2 | 1 | 1 | 1 | 0 | PASS |
| 2 | 3 | 1 | 1 | 1 | 0 | PASS |
| 2 | 4 | 1 | 1 | 1 | 0 | PASS |
| 2 | 5 | 1 | 1 | 1 | 0 | PASS |
| 2 | 6 | 1 | 1 | 1 | 0 | PASS |
| 2 | 7 | 1 | 1 | 1 | 0 | PASS |
| 2 | 8 | 1 | 1 | 1 | 0 | PASS |
| 2 | 9 | 1 | 1 | 1 | 0 | PASS |
| 2 | 10 | 1 | 1 | 1 | 0 | PASS |
| 8 | 1 | 1 | 7 | 1 | 0 | PASS |
| 8 | 2 | 1 | 7 | 1 | 0 | PASS |
| 8 | 3 | 1 | 7 | 1 | 0 | PASS |
| 8 | 4 | 1 | 7 | 1 | 0 | PASS |
| 8 | 5 | 1 | 7 | 1 | 0 | PASS |
| 8 | 6 | 1 | 7 | 1 | 0 | PASS |
| 8 | 7 | 1 | 7 | 1 | 0 | PASS |
| 8 | 8 | 1 | 7 | 1 | 0 | PASS |
| 8 | 9 | 1 | 7 | 1 | 0 | PASS |
| 8 | 10 | 1 | 7 | 1 | 0 | PASS |
| 16 | 1 | 1 | 15 | 1 | 0 | PASS |
| 16 | 2 | 1 | 15 | 1 | 0 | PASS |
| 16 | 3 | 1 | 15 | 1 | 0 | PASS |
| 16 | 4 | 1 | 15 | 1 | 0 | PASS |
| 16 | 5 | 1 | 15 | 1 | 0 | PASS |
| 16 | 6 | 1 | 15 | 1 | 0 | PASS |
| 16 | 7 | 1 | 15 | 1 | 0 | PASS |
| 16 | 8 | 1 | 15 | 1 | 0 | PASS |
| 16 | 9 | 1 | 15 | 1 | 0 | PASS |
| 16 | 10 | 1 | 15 | 1 | 0 | PASS |
| 32 | 1 | 1 | 31 | 1 | 0 | PASS |
| 32 | 2 | 1 | 31 | 1 | 0 | PASS |
| 32 | 3 | 1 | 31 | 1 | 0 | PASS |
| 32 | 4 | 1 | 31 | 1 | 0 | PASS |
| 32 | 5 | 1 | 31 | 1 | 0 | PASS |
| 32 | 6 | 1 | 31 | 1 | 0 | PASS |
| 32 | 7 | 1 | 31 | 1 | 0 | PASS |
| 32 | 8 | 1 | 31 | 1 | 0 | PASS |
| 32 | 9 | 1 | 31 | 1 | 0 | PASS |
| 32 | 10 | 1 | 31 | 1 | 0 | PASS |

## Limitations

- Uses the project's MockCloud and temporary SQLite databases.
- All requests in each trial have the same agent and semantic effect.
- Each request has a distinct request ID and a separately issued authorization.
- This tests concurrent duplicate verification, not real cloud-provider concurrency.
- Results are specific to this machine, SQLite configuration, and prototype.
