# Patent-Oriented Technical Description and Claim Directions

> **Not legal advice. No guarantee of patentability.** A registered patent professional must review any claims and run a formal prior-art search (patent databases and non-patent literature) before anything is filed. Publishing your report or demo publicly can affect patent rights in some countries - ask the professional *before* you publish.

## 1. What is already disclosed (do not claim)
* Semantic rollback attacks, Action Replay, Authority Resurrection, effect log with replay-or-fork (ACRFence).
* Checkpoint/restore of agent environments (DeltaBox, Crab and others).
* Idempotency keys, unique constraints, single-use tokens, HMAC signatures, signed receipts, finality/receipt gating (conventional practice and the Das IETF drafts, which also mention timeouts and replay).
* Using database transactions for atomic check-and-insert.

## 2. Candidate narrower combination (to be tested against prior art)
1. Versioned, registered schemas that classify each field as effect-bearing or transient and carry normalization rules.
2. A deterministic transaction identity (SHA-256 over canonical JSON that includes schema name + version) independent of request IDs, with **no model inference** in the decision path.
3. An execution epoch held in a store outside the agent's restorable state, monotonic, with unused authorizations invalidated when the epoch changes.
4. Authorization tokens bound to (agent, digest, epoch, nonce), consumed in the **same atomic transaction** that reserves the ledger row; a blocked duplicate returns the token.
5. A ledger state machine with UNKNOWN and reconciliation through an external transaction-reference lookup; blind re-execution is prohibited while UNKNOWN.

## 3. Technical differentiation (what to investigate)
| Point | Question to settle with prior art |
|---|---|
| Deterministic vs LLM comparison | Does any prior art decide equivalence by compiled schema rules alone? |
| Schema versioning | Is digest stability across schema versions disclosed? (Our v1.0 only includes the version in the digest; migration is future work.) |
| Epoch-bound token invalidation | Is invalidation of unused tokens on restoration disclosed? |
| Single atomic step | Is consuming the nonce and reserving the digest in one transaction disclosed? |
| UNKNOWN handling | Is "block + reconcile by reference" in a digest-keyed ledger disclosed? |

## 4. Draft claim directions (illustrative wording for discussion with a professional)
**Independent system claim (draft):** A system for verifying external operations requested by an agent whose state is restorable from a checkpoint, comprising: a processor and a persistent store that is not restored with the agent's state; a schema registry storing versioned schemas that identify effect-bearing parameters and transient parameters of an operation type; a canonicalizer configured to validate a request against a registered schema, exclude the transient parameters, normalize the effect-bearing parameters, and generate a canonical representation; a digest generator configured to generate a digest of the canonical representation including a schema identifier and version; an epoch manager configured to maintain, in the persistent store, a monotonically increasing execution epoch for the agent; and a verifier configured to, within a single atomic transaction of the persistent store, (i) compare a claimed epoch with the execution epoch, (ii) determine that a single-use authorization bound to the digest and the execution epoch has not been consumed and mark it consumed, and (iii) determine that no ledger entry exists for the agent and the digest and create one, and otherwise block forwarding of the operation.

**Independent method claim (draft):** A method comprising the corresponding steps: receiving a request; canonicalizing; hashing; reading the external epoch; verifying and consuming authorization and inserting a ledger entry atomically; forwarding only when inserted; on an indeterminate outcome, setting the entry to an unknown state, refusing re-forwarding of any request with the same digest, and resolving the state by querying the external service with a transaction reference derived from the digest.

**Dependent claim directions:** normalization rules (region aliases, decimal rounding); schema versioning; returning a token when a duplicate is blocked; epoch increment on restore events; invalidation of unused tokens on epoch change; HMAC-signed receipts; failed-state retry with fresh authorization; per-agent scoping; DynamoDB `TransactWriteItems` realization; stale-PENDING sweeper.

## 5. Technical advantages (to be supported by measurements)
Deterministic and explainable decisions; low latency (we measured < 1 ms average verification in the local prototype - your numbers will differ); no external model dependency; safe under concurrency; honest handling of unknown outcomes.

## 6. Likely objections
* Obvious combination of idempotency + replay logs + token revocation.
* ACRFence already covers the rollback problem; your contribution may be considered an implementation choice.
* Business-method / abstract-idea objections in some jurisdictions; emphasize the concrete technical improvement (duplicate prevention under crash recovery and concurrency).
* Software-only epoch gives no hardware guarantee.

## 7. Experiments still needed
Comparison with an LLM-based semantic comparator (accuracy, latency, cost); schema-change experiments; crash injection at every step (before commit, after cloud call, after cloud commit); multi-process and DynamoDB concurrency tests; adversarial inputs that try to confuse normalization (Unicode, case, whitespace, numeric formats); a false-positive study (legitimately repeated operations); real cloud API with reference lookup.
