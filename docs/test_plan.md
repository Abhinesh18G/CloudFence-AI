# Test Plan

Run all: `python -m pytest tests -v` (or `python -m unittest discover -s tests -t .`).

| Test | Description | Expected | Automated by |
|---|---|---|---|
| T1 | Same transaction, different request ID | BLOCKED_DUPLICATE | `test_duplicates.py::test_same_tx_different_request_id_blocked` |
| T2 | Same transaction after checkpoint restore | Blocked, 1 cloud resource | `test_duplicates.py::test_duplicate_after_checkpoint_restore_blocked`, `test_epoch.py::test_stale_epoch_request_rejected` |
| T3 | Different project, same resource type | Accepted | `test_duplicates.py::test_different_project_accepted` |
| T4 | Consumed authorization reused | REJECTED_AUTH / AUTH_CONSUMED | `test_authorization.py` |
| T5 | Concurrent identical requests | Exactly one executes | `test_concurrency.py` |
| T6 | Invalid / incomplete request | REJECTED_INVALID, no execution | `test_duplicates.py`, `test_canonicalizer.py` |
| T7 | Response lost | UNKNOWN, then reconcile, no re-execution | `test_recovery.py` |
| T8 | Normal execution | CONFIRMED + verified receipt | `test_duplicates.py` |
| E1-E5 | Experiments (100 rollbacks, latency, overhead, throughput) | measured | `python main.py experiments` |

Extra tests: forged signature, wrong agent, wrong digest, epoch monotonicity, illegal state transition, failed-then-retry, lookup outage.
API tests (`test_api.py`) run only if FastAPI and httpx are installed.
