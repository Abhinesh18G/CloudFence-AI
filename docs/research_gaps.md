# Research Gaps (beginner-friendly)

> These are *research opportunities to investigate*. We do **not** claim they are globally unsolved. See `prior_art_comparison.md` for overlaps with existing work.

| ID | Gap | Plain-language meaning | Where in our code |
|---|---|---|---|
| RG1 | Deterministic semantic identification | Decide "same operation?" by rules (a schema), not by request ID or by asking a language model. Separate *effect-bearing* fields from *temporary* fields. | `canonicalizer.py` |
| RG2 | Rollback-resistant execution epochs | A counter (Epoch 1, 2, 3...) stored in a database the agent cannot rewind. Each restore increments it; old checkpoints cannot lower it. | `epoch_manager.py`, table `epochs` |
| RG3 | Semantic transaction deduplication | Hash the canonical form (SHA-256). Same effect -> same digest, whatever the request ID. | `digest_generator.py`, `UNIQUE(agent_id,digest)` |
| RG4 | Authorization resurrection prevention | A single-use permission, once used, stays used in the database even if the agent's checkpoint still contains it. | `authorization.py`, table `authorizations` |
| RG5 | Atomic transaction verification | If many identical requests arrive at once, exactly one wins. Done with `BEGIN IMMEDIATE`, a conditional UPDATE, and a UNIQUE constraint. | `transaction_ledger.py` |
| RG6 | Low-overhead verification | Rule-based checks should be much cheaper than model-based comparison. We can *measure* our overhead; comparing against an LLM analyzer needs an extra experiment (not included). | `run_experiments.py` |

## Examples
* Effect-bearing: account_id, project_id, resource_type, region (for transfers: destination, amount, currency).
* Temporary: request_id, timestamp, trace_id, log_metadata, agent_epoch.

## Epoch example
Initial run = Epoch 1; first restore = Epoch 2; second restore = Epoch 3. Stored in SQLite (locally) or a DynamoDB item updated with an atomic `ADD` (cloud option).
