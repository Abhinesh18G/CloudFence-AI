# CloudFence: Related Work and Research-Differentiation Assessment

**Status:** Draft for academic review, based on the CloudFence prototype documentation and publicly accessible sources checked on 12 December 2026. This is not a formal systematic literature review, patent search, or legal opinion.

## 1. Scope and current project implementation

CloudFence is a constrained prototype for preventing repeated external operations when an agent restores an earlier checkpoint and regenerates a request with a different transport/request identifier. Its implementation includes:

- Registered, versioned operation schemas (`version: 1.0`) for `create_storage_bucket` and `transfer_funds`.
- Canonicalization of effect-bearing fields, rejection of unknown/ambiguous fields, and deterministic JSON serialization.
- SHA-256 transaction identity and a uniqueness constraint scoped by agent and digest.
- Persistent software execution epochs, HMAC-protected single-use authorizations, and transactional ledger updates.
- `PENDING`, `CONFIRMED`, `FAILED`, and `UNKNOWN` transaction handling, with reconciliation by transaction reference.
- A FastAPI proxy, SQLite ledger, mock cloud resource provider, and Streamlit dashboard.

The prototype is not a general agent runtime, does not independently attest its database against a privileged host rollback, and has not demonstrated exactly-once execution against arbitrary external cloud providers. Its mock cloud supports lookup by transaction reference; a real provider must offer a suitable idempotency or reconciliation interface for comparable guarantees.

## 2. Closest related research

### 2.1 ACRFence (Zheng et al., 2026)

ACRFence is the closest direct research comparison. It identifies semantic rollback attacks after agent checkpoint restoration, including Action Replay and Authority Resurrection. Its proposed mitigation records irreversible tool effects at the tool boundary and uses an analyzer LLM on the restore path to compare a regenerated call with recorded effects. It can return a recorded response for an equivalent call, block a semantically different call pending a fork, and detect reuse of consumed credentials.

**Overlap:** same high-level threat; repeated external effects after restore; consumed-credential replay; effect history and replay prevention.

**Difference in the described design:** CloudFence uses explicitly registered operation schemas and deterministic normalization/canonical JSON to derive a digest, then applies a database uniqueness check and authorization/epoch checks. ACRFence describes OS-level effect capture (including eBPF monitoring) and LLM-based semantic comparison, with a framework-agnostic tool-boundary proxy. These are different design choices, not proof that one approach is categorically safer or faster.

**Implication:** CloudFence must not claim to be the first solution to semantic rollback or authority resurrection. A fair evaluation should compare deterministic schema-based classification with an LLM-based analyzer under the same request pairs, including ambiguous and previously unseen operations.

Source: https://arxiv.org/abs/2603.20625

### 2.2 Execution-Finality Part 6 Internet-Draft (S. Das, 26 October 2026)

This individual Internet-Draft is a particularly important overlap and must be discussed explicitly. It describes verified actual-effect receipts, single-use causal continuation conditions, protected state, receipt consumption, canonical effect descriptions, deterministic type/serialization rules, canonical JSON or typed structures, SQL/compare-and-swap state, and indeterminate outcomes after timeouts. It also describes reconciliation rather than blindly resubmitting an uncertain operation.

**Overlap:** canonical operation descriptors; schema versions; protected state and single-use consumption; serializable SQL/CAS and uniqueness; timeout/indeterminate states; receiver-side reconciliation; atomic consumption and replay protection.

**Difference in emphasis:** the draft's central architecture is causal, receipt-gated continuation: a later consequential operation is withheld until qualified evidence establishes an earlier real-world effect, with a validator and independently enforcing finality sink. CloudFence's current prototype is a transaction-verification proxy for deduplicating an operation and reconciling its own uncertain result. It does not implement the draft's complete validator/finality-sink architecture, independent effect witnesses, or receipt-gated multi-phase workflow.

The draft is an **individual Internet-Draft**, not an IETF standard and not endorsed by the IETF standards process. It should be cited as work in progress, not as an adopted standard. Its overlap is nevertheless technically material and cannot be ignored in a novelty discussion.

Sources:
- https://datatracker.ietf.org/doc/draft-das-causal-effect-receipts/
- Canonicalization/effect description: Section 7.3.
- Authorization and receipt-state database: Section 7.8.
- Indeterminate outcomes and reconciliation: Section 7.11.
- Single-use consumption and replay protection: Sections 4.15 and 5.11.

### 2.3 DART: Semantic Recoverability for Structured Tool Agents (Yang et al., 2026)

DART addresses whether restoring a local checkpoint is semantically admissible when downstream consumers may already have committed work. It localizes a failed instance, identifies semantically recoverable boundaries, and selects a restore point that preserves downstream commitments or blocks the restore.

**Overlap:** semantic safety around checkpoint restore and committed external/downstream effects.

**Difference in emphasis:** DART reasons about admissible restore points and dependency/effect constraints. CloudFence's current mechanism operates at the transaction boundary and determines whether a proposed operation has already been recorded for an agent.

Source: https://arxiv.org/abs/2605.23311

### 2.4 Crab: A Semantics-Aware Checkpoint/Restore Runtime for Agent Sandboxes (Wu et al., 2026)

Crab uses OS-visible effects and eBPF inspection to decide checkpoint granularity and coordinate checkpoint traffic across sandboxes. Its focus is improving recovery correctness and checkpoint efficiency while bridging the gap between agent-level tool calls and OS-level effects.

**Overlap:** semantics-aware checkpoint/restore and observation of effects not represented in agent chat or application state.

**Difference in emphasis:** Crab optimizes checkpoint placement and sandbox recovery; CloudFence verifies external transaction identity, authorization state, and transaction outcomes. Crab is relevant systems context, not a direct substitute for CloudFence's ledger.

Source: https://arxiv.org/abs/2604.28138

### 2.5 Safe to Resume? (Wu et al., arXiv:2608.29381, 2026)

This work studies execution-continuity failures caused by agent rollback, develops a model of recovery boundaries and state dependencies, and reports attacks involving stale dependencies, nondeterministic replay, and unrecorded external effects across agent frameworks.

**Overlap:** rollback-related security failures and repeated external side effects.

**Difference in emphasis:** the paper is primarily a threat analysis and evaluation of rollback failure modes; CloudFence is a proposed transaction-verification implementation.

Source: https://arxiv.org/abs/2608.29381

## 3. Established engineering approaches

### 3.1 Idempotency keys and client tokens

The IETF HTTPAPI Idempotency-Key document describes a client-generated key used by a resource to recognize retries of the same request. AWS ECS and EC2 documentation similarly describe client tokens and the behavior of retries using the same token and parameters.

**Relevance:** these mechanisms are essential baselines. They work when the caller preserves and reuses the same key and the provider supports the token. CloudFence's motivating case is a restored agent generating a new request ID/key for an operation with the same effect-bearing fields. The experiment should compare request-ID-only deduplication, provider-style stable idempotency keys, and CloudFence semantic digests. Do not claim that all idempotency systems fail after restore; a stable key stored outside the rolled-back state can address this case.

Sources:
- IETF HTTPAPI Internet-Draft: https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
- AWS ECS: https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ECS_Idempotency.html
- AWS EC2: https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html

### 3.2 Durable execution

Temporal documents durable workflow execution using event history to preserve workflow progress and replay completed results rather than rerunning completed workflow steps. Its guidance also emphasizes designing Activities to be idempotent and handling retries carefully.

**Relevance:** durable execution is a complementary systems approach. It can preserve orchestration progress, but external Activities still need correct idempotency and side-effect handling. CloudFence should be compared as a transaction-boundary protection layer, not described as a replacement for durable workflow engines.

Sources:
- https://docs.temporal.io/durable-execution
- https://github.com/temporalio/documentation/blob/main/docs/best-practices/error-handling.mdx

## 4. Comparison matrix

| Capability | ACRFence | Execution-Finality Part 6 draft | DART | Crab | Conventional idempotency | CloudFence prototype |
|---|---|---|---|---|---|---|
| Agent rollback/restore threat | Direct focus | Related workflow/phase threat | Direct focus | Direct focus | Not its main focus | Target use case |
| Semantic/effect description | LLM compares recorded tool effects | Typed effect descriptors and canonicalization described | Effect/dependency constraints | OS-visible effect classification | Usually same-key/same-parameters | Fixed registered schemas |
| Stable identity independent of request ID | Semantic comparison of regenerated calls | Operation/receipt/phase identity described | Not the central mechanism | Not the central mechanism | Stable client token | Canonical JSON + SHA-256 digest |
| Single-use authority consumption | Stateful credential validation | Explicit protected single-use consumption | Not central | Not central | Not generally provided by key alone | HMAC token + persistent consumed state |
| Persistent epoch/generation | Restore-aware effect history | Generations/epochs appear in broader draft model | Recovery-boundary state | Checkpoint metadata | Provider-specific scope/TTL | Software execution epoch in SQLite |
| Atomic concurrent deduplication | Not the central described mechanism | Atomic consumption/CAS described | Not central | Not central | Provider-specific | SQLite transaction + uniqueness |
| Unknown outcome/reconciliation | Replay/recorded result approach | Explicit indeterminate state and reconciliation | Not central | Not central | Provider-specific behavior | UNKNOWN + lookup by tx_ref |
| Primary purpose | Prevent semantic replay at tool boundary | Gate successor effects on verified predecessor receipts | Choose safe restore points | Improve checkpoint correctness/efficiency | Make same-key retries safe | Deduplicate and verify operations in a constrained proxy |

**Reading the matrix:** “Not central” or an empty emphasis does not mean the work cannot implement that feature. The matrix summarizes each work's stated primary design and publicly described mechanisms. It is not a claim of exhaustive feature absence.

## 5. Defensible research positioning

A safe positioning statement for the current prototype is:

> CloudFence is a constrained prototype that evaluates a deterministic, schema-driven transaction-verification path for agent-generated external operations. It combines effect-field canonicalization, request-ID-independent transaction digests, persistent software execution epochs, single-use authorization state, atomic ledger checks, and explicit UNKNOWN-state reconciliation. Its contribution is an integrated implementation and preliminary empirical evaluation of these mechanisms in a mock-cloud, single-node SQLite setting. It does not claim to originate semantic rollback protection, single-use authorization, canonical serialization, transaction ledgers, or receipt-based recovery individually.

Do **not** use these claims without further evidence:

- “The first framework to prevent semantic rollback attacks.”
- “The first deterministic semantic deduplication system.”
- “Provides exactly-once execution for any cloud API.”
- “Rollback-proof” or “tamper-proof” epochs. The current epoch is stored in software-controlled SQLite and is not hardware-attested against privileged database rollback.
- “Outperforms ACRFence” or “outperforms LLM analysis.” No direct, controlled comparison has been performed.

## 6. Research experiments needed to strengthen differentiation

1. **Baseline comparison:** request-ID-only deduplication, stable idempotency key, CloudFence semantic digest. Include same operation with a new request ID and a new key; also include genuinely changed effect fields.
2. **Deterministic-vs-LLM comparison:** use a fixed labelled dataset of equivalent, non-equivalent, ambiguous, and unseen operation pairs. Measure classification accuracy, false-accept rate, false-reject rate, latency, and resource use. Do not claim an ACRFence reproduction unless its implementation is independently reproduced or authors' code is used under its terms.
3. **Schema evolution:** test v1-to-v2 schema changes, canonicalization stability, migration policy, and whether old digests remain comparable. This is important because merely storing a schema version does not itself solve cross-version identity.
4. **Concurrency and crash matrix:** vary concurrent workers, database contention, crash points, and lookup availability. Report when the system fails closed and how long UNKNOWN states remain unresolved.
5. **External-service assumptions:** test a provider with stable idempotency tokens and a provider with transaction-reference lookup. Explicitly document behavior when neither is available.
6. **Threat-model boundary:** test restore of the agent only versus rollback of the host/database itself. The current software epoch design should not be represented as protecting against an attacker who can restore the authoritative SQLite database snapshot.

## 7. Bibliography / source links

1. Y. Zheng, Y. Yang, W. Zhang, and A. Quinn, “ACRFence: Preventing Semantic Rollback Attacks in Agent Checkpoint-Restore,” arXiv:2603.20625, 2026. https://arxiv.org/abs/2603.20625
2. K. Yang et al., “DART: Semantic Recoverability for Structured Tool Agents,” arXiv:2605.23311, 2026. https://arxiv.org/abs/2605.23311
3. T. Wu et al., “Crab: A Semantics-Aware Checkpoint/Restore Runtime for Agent Sandboxes,” arXiv:2604.28138, 2026. https://arxiv.org/abs/2604.28138
4. G. Wu et al., “Safe to Resume? Breaking Execution Continuity of Agent Execution via Rollback,” arXiv:2608.29381, 2026. https://arxiv.org/abs/2608.29381
5. S. Das, “Secure AI Execution-Finality for iOS, Android, and Cross-Platform AI Agents, Part 6: Verified Actual-Effect Receipts and Protected Causal Continuation,” individual IETF Internet-Draft, draft-das-causal-effect-receipts-00, 26 October 2026. https://datatracker.ietf.org/doc/draft-das-causal-effect-receipts/
6. J. Jena, S. Dalal, and D. Tishkin, “The Idempotency-Key HTTP Header Field,” IETF HTTPAPI Working Group Internet-Draft, draft-ietf-httpapi-idempotency-key-header-09, 21 November 2026. https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/
7. Amazon Web Services, “Ensuring idempotency in Amazon Elastic Container Service,” documentation. https://docs.aws.amazon.com/AmazonECS/latest/developerguide/ECS_Idempotency.html
8. Amazon Web Services, “Ensuring idempotency in Amazon EC2 API requests,” documentation. https://docs.aws.amazon.com/ec2/latest/devguide/ec2-api-idempotency.html
9. Temporal Technologies, “What is Durable Execution?,” documentation. https://docs.temporal.io/durable-execution

## 8. Review notes

- The prior-art comparison in the original CloudFence project states that it was a quick review and not a formal search. Preserve that qualification.
- The DeltaBox reference in the original project notes was not independently identified and verified in this review. Do not cite or compare it until its exact paper/title/authors/URL are confirmed.
- Internet-Drafts are works in progress. The IETF Datatracker explicitly says an individual Internet-Draft is not endorsed by the IETF standards process. Cite draft-das-causal-effect-receipts-00 as an individual work in progress, not an IETF standard.
- This review is not a patentability or freedom-to-operate assessment. A patent database search and professional review would be needed for those questions.
