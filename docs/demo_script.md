# Demonstration Script (8-10 minutes)

Preparation: `scripts\reset_database.bat`, then start `scripts\run_backend.bat` (browser tab 1: http://127.0.0.1:8000/docs) and `scripts\run_dashboard.bat` (tab 2: http://localhost:8501).

| Min | Step | What to do / say | What the audience sees |
|---|---|---|---|
| 0:00 | 1. Open application | "CloudFence sits between an AI agent and the cloud." Show architecture.png | Diagram, Swagger, dashboard |
| 1:00 | 2. Normal transaction | In Swagger: `POST /authorize` with `examples/normal_request.json` (agent_id `agent-1`), copy the token, then `POST /execute` with `{agent_id, request, authorization, agent_epoch: 1}` | `final_decision: EXECUTED`, receipt |
| 2:00 | 3. Semantic digest | Show `digest` and `canonical_json` in the response and in the dashboard "Digests" tab | 64-hex SHA-256 |
| 3:00 | 4. Same op, new request ID | Authorize + execute `examples/duplicate_request.json` (REQ205) | `BLOCKED_DUPLICATE` |
| 4:00 | 5. Duplicate blocked | Dashboard "Blocked / Rejected": cloud resources still 1 | Metric "Duplicate cloud executions = 0" |
| 5:00 | 6. Checkpoint restore | `POST /agents/agent-1/restore` -> epoch 2 | Epoch table shows 2 |
| 6:00 | 7. Replay rejected | Execute with the OLD token and `agent_epoch: 1` -> `REJECTED_STALE_EPOCH`; again with `agent_epoch: 2` -> `AUTH_CONSUMED` | Two different reasons |
| 7:00 | 8. Different project | Authorize+execute `examples/modified_request.json` (Project B) | Accepted, new digest |
| 7:45 | 9. Lost response | `POST /admin/fail-mode {"fail_mode":"lose_response"}`, execute a new bucket -> UNKNOWN; retry -> `BLOCKED_UNKNOWN_OUTCOME`; reset fail mode; `POST /transactions/{id}/reconcile` -> CONFIRMED | UNKNOWN then CONFIRMED, one resource |
| 9:00 | 10. Results | Show `python main.py experiments` output or `docs/experimental_results_sandbox_run.md` (say whose machine) and run tests | 0 duplicates in 100 rollbacks (baseline 100) |

Backup plan if the servers fail: `python main.py demo` reproduces the same story in one terminal window.
