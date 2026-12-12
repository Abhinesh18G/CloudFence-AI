# Prior-Art Comparison (starting point, NOT a formal search)

**Read this carefully:** this table comes from a quick review of public abstracts and summaries (March-October 2026 publications). I did not read every paper in full and I did not search patent databases. You must read the sources yourself and a registered patent professional must do a formal search.

## Sources checked
* **ACRFence** - Zheng, Yang, Zhang, Quinn, "Preventing Semantic Rollback Attacks in Agent Checkpoint-Restore", arXiv 2603.20625 (Mar 2026). Names *Action Replay* and *Authority Resurrection*; records irreversible tool effects and enforces replay-or-fork after restore; compares new calls with logged effects using an analyzer LLM; handles consumed-credential reuse (stateful validation/revocation).
* **DeltaBox** - cited by other papers as providing low-latency filesystem and process-state rollback for agents. I have not read it; it appears to be about *restoring state*, not deduplicating external effects. Verify.
* **Conventional idempotency** - idempotency keys / request-ID deduplication (e.g. payment APIs), unique constraints, exactly-once-by-design patterns. Works only if the retry reuses the same key.
* **Receipt-gated execution disclosures** - IETF Internet-Drafts by S. Das (e.g. draft-das-receipt-gated-iev-00, draft-das-causal-effect-receipts-00, Oct 2026), which describe receipts, finality sinks, and mention timeouts/replay; the author states a patent-pending PCT. Very broad; read in detail.
* Related: Crab (checkpoint/restore for sandboxes), DART (semantic recoverability), "Safe to Resume?" (rollback failure study), Cordon/Atomix (staged effects/outbox).

## Feature matrix (Y = disclosed/likely overlaps, P = partly, ? = verify, N = not as far as I saw)
| Feature | ACRFence | DeltaBox | Idempotency keys | Receipt-gated drafts | CloudFence prototype |
|---|---|---|---|---|---|
| Detects repeated effect after restore | Y | N | N (needs same key) | P | Y |
| Semantic equivalence method | Analyzer LLM | - | Exact key match | ? | Deterministic schema canonicalizer |
| Versioned schema-based canonical form + SHA-256 digest | N? | N | N | ? | Y |
| Consumed-credential / authority resurrection handling | Y | N | N | P | Y (nonce + digest + epoch bound) |
| External epoch outside agent state | ? | N | N | ? | Y (software only) |
| Atomic verification under concurrency | ? | N | Y (typical for keys) | ? | Y |
| Uncertain-outcome (UNKNOWN) + reconciliation by reference | ? | N | P | P (timeouts noted) | Y |
| Needs no LLM at decision time | N | Y | Y | ? | Y |
| Needs OS/sandbox-level interception | Y (OS-level capture) | Y | N | ? | N (API proxy) |

## Overlaps (be honest in your report)
* The *problem* (semantic rollback attacks) and the two attack classes belong to ACRFence.
* "Effect log + block replay" is the core idea of ACRFence.
* Single-use credentials, unique constraints and receipts are well-known mechanisms.

## Narrower direction to investigate (not a claim of novelty)
The combination: (1) **versioned schema-compiled canonicalization** (2) producing a **deterministic digest independent of transport IDs**, (3) bound together with **external epoch + nonce consumption** in (4) **one atomic verification step**, plus (5) **ambiguity-aware UNKNOWN handling by transaction-reference reconciliation**, and (6) **no model inference in the decision path**.
Questions that decide whether this is meaningfully different: Does ACRFence's deterministic fast path already do schema-based field matching? Do the Das drafts already disclose digest-keyed ledgers with epochs? What is new about *versioned* schemas (e.g. schema migration keeping digests stable)?
