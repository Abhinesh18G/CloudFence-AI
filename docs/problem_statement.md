# Problem Statement

## Scenario
A user asks an AI agent: "Create a storage bucket for Project A in Mumbai."
The agent sends REQ101 (Project A, Storage Bucket, Mumbai). The cloud executes it. The agent crashes before saving its state. After restoring the previous checkpoint it regenerates the task and sends REQ205 with the **same effect but a different request ID**.

* Request-ID deduplication sees a new ID and executes again -> duplicate bucket.
* A request for **Project B** is a genuinely different operation and must still be allowed.
* A single-use authorization held inside the old checkpoint looks unused to the agent, so it may be **used again**.

## Formal problem statement
Given an AI agent whose internal state can be rewound by checkpoint restoration, design a cloud-side verification layer that (a) decides whether two requests represent the same external effect independently of transport metadata, (b) keeps execution epochs and consumed-authorization records outside the agent's restorable state, (c) performs verification and consumption atomically under concurrency, and (d) never blindly repeats an operation whose external outcome is unknown.

## Four situations CloudFence must distinguish
| # | Situation | Required outcome |
|---|---|---|
| 1 | Repeated operation, different request ID | BLOCKED_DUPLICATE |
| 2 | Genuinely different operation | Accepted |
| 3 | Already-consumed authorization | REJECTED_AUTH (AUTH_CONSUMED) |
| 4 | Incomplete / ambiguous outcome | UNKNOWN, then reconcile; never blind retry |

## Objectives (proposed - not results)
1. Build a schema-driven canonicalizer. 2. Generate SHA-256 semantic digests. 3. Keep persistent external epochs. 4. Enforce single-use, digest-bound authorization. 5. Maintain an atomic ledger with safe state transitions. 6. Handle UNKNOWN with reconciliation. 7. Measure duplicate rate, unauthorized rate, latency (average, P95), overhead, throughput. Experimental target: zero duplicate commits in 100 controlled rollback tests (a target, not an assumption).
