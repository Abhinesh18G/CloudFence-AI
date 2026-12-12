# CloudFence AI - Project Report (template with full text)

Replace `<...>` with your details. Sections 18 and 19+ separate **proposed objectives** from **measured results**. Never write a result you did not measure.

## 1. Final Project Title
CloudFence: A Schema-Driven Deterministic Transaction Verification and Rollback Protection Framework for Cloud-Based AI Agents.

## 2. Abstract
AI agents that manage cloud resources can restore an earlier checkpoint after a crash. The restored agent has forgotten completed operations and may regenerate them with new request identifiers, causing duplicate external operations and reuse of consumed authorizations. This project proposes and prototypes CloudFence AI, a cloud-side verification proxy that (1) canonicalizes requests with registered schemas, (2) identifies each operation by a SHA-256 digest of its effect-bearing parameters, (3) tracks execution epochs and authorization consumption in a persistent store outside the agent's restorable state, (4) verifies and records transactions atomically, and (5) handles uncertain outcomes through an UNKNOWN state and reference-based reconciliation. The prototype uses Python, SQLite, FastAPI, and a mock cloud service. Experimental results are reported in Section 18 and were measured, not assumed.

## 3. Introduction
Cloud automation increasingly uses LLM agents. Frameworks provide checkpoint/restore to recover from errors, advising developers to make tool calls safe to retry. That advice assumes the retried call is identical; ACRFence (2026) shows regenerated calls can differ, creating "semantic rollback attacks". This project studies a deterministic, schema-based defence at the cloud API boundary.

## 4. Problem Statement
See `problem_statement.md`.

## 5. Existing System
Request-ID idempotency (the server remembers IDs); retry-safe tool design; checkpoint/restore systems (DeltaBox, Crab); ACRFence (effect log with replay-or-fork, analyzer LLM for semantic comparison); receipt-gated execution drafts.

## 6. Limitations of Existing Approaches
* Request-ID deduplication fails when the ID changes.
* Developer-enforced idempotency cannot be assumed for regenerated calls.
* Model-based semantic comparison adds latency, cost and non-determinism (to be measured by future work).
* Checkpoint systems restore state but do not by themselves stop duplicate external effects.
(Cite your own reading of the sources; see `prior_art_comparison.md`.)

## 7. Research Gaps
RG1-RG6 in `research_gaps.md`, stated as opportunities, not as globally unsolved problems.

## 8. Proposed System
CloudFence Proxy with five mechanisms: Schema Canonicalizer, SHA-256 Digest Generator, External Execution Epoch Manager, Authorization Verifier, Atomic Transaction Ledger (with UNKNOWN/reconciliation).

## 9. Project Objectives
(1) Canonical identity independent of request ID. (2) Block duplicate external operations after restore. (3) Reject consumed authorizations. (4) Safe concurrency. (5) No blind retry on unknown outcome. (6) Measure overhead.

## 10. System Architecture
`diagrams/architecture.png`, `diagrams/sequence.png`, `diagrams/workflow.png`; component table in `architecture.md`.

## 11. Hardware and Software Requirements
Hardware: any laptop with 4 GB RAM (8 GB recommended). Software: Windows 10/11, Python 3.10+, VS Code, a browser; packages in `requirements.txt` (FastAPI, Uvicorn, Pydantic, Streamlit, pandas, pytest); optional Docker, Git, AWS account.

## 12. Module Descriptions
See the table in `architecture.md`.

## 13. Methodology
Design-and-experiment method: define threat scenarios, build prototype, test eight scenarios, run controlled experiments. Details in `methodology.md`.

## 14. Algorithm
Verification algorithm in `methodology.md` (14 steps).

## 15. Database Design
`database_design.md`, `database/schema.sql`.

## 16. Implementation Details
* Python standard library for the core (hashlib, hmac, sqlite3, threading, decimal).
* SHA-256: `hashlib.sha256(canonical_json.encode("utf-8")).hexdigest()`.
* HMAC-SHA256 signing of tokens and receipts using `CLOUDFENCE_SECRET`.
* `BEGIN IMMEDIATE` transactions; WAL mode; busy timeout.
* FastAPI wraps `CloudFenceProxy`; Streamlit reads the same database.

## 17. Test Cases
Table in `test_plan.md` (T1-T8 and additional tests).

## 18. Experimental Results (measured)
Run `python main.py experiments` on YOUR computer and paste `results/experiment_results.md` here with your hardware description. For reference, one run in the development sandbox (Linux, Python 3.12) is in `docs/experimental_results_sandbox_run.md`: it showed 100 duplicate commits for a request-ID-only baseline versus 0 for CloudFence in 100 rollback tests; the zero is an observed outcome of this prototype's simulated scenarios, not a general guarantee. Latency numbers include only local SQLite and an in-process mock cloud; they do not represent real network cloud APIs. Comparison against an LLM-based comparator was NOT performed.

## 19. Advantages
Deterministic and explainable; no model dependency; low local overhead; audit trail; works at API boundary without OS-level interception; safe under concurrent identical requests.

## 20. Limitations
* Software-only epochs (no hardware attestation); anyone who controls the database controls the epochs.
* Identical operations intentionally repeated are blocked (need an intent identifier in the schema).
* Schemas must be written for each operation type; unregistered operations are rejected.
* Exactly-once execution against arbitrary services is NOT provided; reconciliation needs a reference lookup.
* "Not found" during reconciliation may be wrong with eventually consistent services.
* SQLite is single-node; Streamlit/FastAPI parts have no authentication.
* Simulated agent and mock cloud only.

## 21. Future Enhancements
Schema versioning/migration tools; intent IDs; DynamoDB production adapter; multi-node tests; LLM-comparator benchmark; authentication/authorization for the API; signed epochs or hardware attestation; real cloud provider integration; compensation actions.

## 22. Conclusion
(Write after your experiments.) The prototype demonstrates that a deterministic schema-based digest, external epochs, single-use authorization records and an atomic ledger can block the evaluated duplicate and replay scenarios in a controlled simulation. Broader claims require further evaluation.

## 23. References
1. Zheng, Y., Yang, Y., Zhang, W., Quinn, A. "ACRFence: Preventing Semantic Rollback Attacks in Agent Checkpoint-Restore." arXiv:2603.20625, 2026.
2. Das, S. "Evidence Is the Key, Not the Log: Receipt-Gated Staged Effectuation..." Internet-Draft draft-das-receipt-gated-iev-00, 2026.
3. Das, S. "Secure AI Execution-Finality ... Part 6: Verified Actual-Effect Receipts..." Internet-Draft draft-das-causal-effect-receipts-00, 2026.
4. Wu, T. et al. "Crab: A Semantics-Aware Checkpoint/Restore Runtime for Agent Sandboxes." arXiv:2604.28138, 2026.
5. "DART: Semantic Recoverability for Structured Tool Agents." arXiv:2605.23311, 2026.
6. "Safe to Resume? Breaking Execution Continuity of Agent Execution via Rollback." arXiv:2608.29381, 2026.
7. DeltaBox - find and cite the original paper (I only saw it cited by [6]).
8. Python docs: hashlib, hmac, sqlite3. FastAPI, Streamlit, AWS DynamoDB documentation.
