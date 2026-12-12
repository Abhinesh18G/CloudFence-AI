# CloudFence AI

**A schema-driven transaction verification and rollback-protection framework for cloud-based AI agents.**

CloudFence is a research prototype that explores how an application can prevent an AI agent from repeating an external operation after restoring an earlier checkpoint and regenerating the request with a different request ID.

> **Project status:** College research prototype — v1.0.0  
> **Evaluation environment:** Windows 11, Python 3.12, SQLite and a simulated cloud provider (`MockCloud`).

## The problem

AI agents can resume from saved checkpoints after interruptions. When an agent restores an older checkpoint, it may generate an operation that has already been performed. If the regenerated request uses a new request ID, ordinary request-ID-based duplicate detection may not recognize it as the same operation.

CloudFence investigates a deterministic verification layer that identifies equivalent transaction effects and checks whether the operation is still authorized before allowing execution.

## How CloudFence works

At a high level, the prototype:

1. Validates an incoming operation against its schema.
2. Canonicalizes the accepted operation.
3. Generates a SHA-256 digest representing its normalized semantic content.
4. Checks the agent's persistent execution epoch and transaction ledger.
5. Verifies a single-use, HMAC-signed authorization token.
6. Records transaction state and coordinates execution through the proxy.
7. Uses an `UNKNOWN` state and reconciliation workflow when the outcome cannot immediately be confirmed.
8. Produces a transaction receipt.

The implementation combines these controls. The experiments do not establish that any one control alone prevents every form of replay.

## Architecture

The repository is organized around these components:

| Component | Responsibility |
|---|---|
| `backend/` | Agent simulation, canonicalization, digest generation, authorization, epoch management, transaction ledger, proxy and recovery logic |
| `database/` | SQLite database helpers and schema |
| `dashboard/` | Streamlit monitoring interface |
| `aws/` | DynamoDB design notes and an adapter implementation |
| `experiments/` | Comparative replay, semantic identity, concurrency, recovery and authorization experiments |
| `tests/` | Automated unit and API tests |
| `diagrams/` | Architecture, workflow and sequence diagrams |
| `docs/` | Project description, methodology, design, related work, limitations and demo instructions |
| `results/` | Markdown and CSV summaries of experiment outputs |
| `docker/` | Docker-related configuration |
| `examples/` | Example transaction requests |
| `scripts/` | Windows helper scripts |

### Architecture diagram

![CloudFence architecture](diagrams/architecture.png)

### Transaction workflow

![CloudFence workflow](diagrams/workflow.png)

### Sequence diagram

![CloudFence sequence diagram](diagrams/sequence.png)

## Main features

- **Schema-driven validation:** Rejects operations that do not conform to the expected transaction structure, including unknown fields.
- **Canonicalization and semantic digest:** Normalizes accepted operation data and computes a SHA-256 digest for semantic comparison.
- **Execution epochs:** Uses persistent agent epochs to reject stale authorization contexts.
- **Single-use authorization:** Uses HMAC-signed authorization tokens with checks for signature, agent, digest, epoch and token consumption.
- **Transaction ledger:** Persists transaction state in SQLite and scopes transaction identity to an agent.
- **Uncertain-outcome handling:** Represents unresolved execution outcomes as `UNKNOWN` and supports reconciliation before retry decisions.
- **Receipts:** Generates transaction receipts for the prototype's execution flow.
- **Evaluation tooling:** Includes repeatable scripts for replay-strategy comparison, semantic identity checks, concurrent replay, recovery and authorization validation.

## Technology stack

- Python 3.12
- FastAPI
- Streamlit
- SQLite
- SHA-256
- HMAC
- Pytest
- Docker configuration (not validated as part of the reported experiments)
- DynamoDB adapter/design (not validated against a live AWS account)

## Experimental evaluation

The reported experiments were run locally against **SQLite and `MockCloud`**. They are prototype-level evaluations, not tests against real cloud-provider APIs.

### Automated tests

The latest reported automated test run completed with:

| Measure | Result |
|---|---:|
| Automated tests passed | **53** |
| Failed tests | **0** |
| Warnings | 1 Starlette deprecation warning |

The warning concerned the Starlette test-client integration with `httpx`; it did not cause a test failure.

Run the suite locally with:

```powershell
python -m pytest tests -v
```

### Replay-strategy comparison

A 100-trial comparison was performed for each scenario:

| Scenario | Request-ID deduplication | Stable idempotency key | CloudFence |
|---|---:|---:|---:|
| Same operation, different request IDs, key preserved | 200 effects | 100 effects | 100 effects |
| Same operation after restore, key regenerated | 200 effects | 200 effects | 100 effects |
| Different payload, same idempotency key | 200 effects | 100 effects, 100 conflicts | 200 effects |

**Interpretation:** When a stable idempotency key is preserved, the simulated stable-key approach blocks the duplicate just as CloudFence does. The comparison's differentiating scenario is a restored agent that regenerates its idempotency key: the simulated key-based approaches no longer identify the retry, while CloudFence's semantic digest does. The stable-key conflict behavior is the policy implemented in this experiment; it should not be treated as universal behavior across providers.

### Other validation experiments

| Experiment | Reported result |
|---|---|
| Semantic identity and schema validation | All 5 checks passed |
| Concurrent replay stress | 40/40 trials passed; 40 executions and 600 blocked requests across 2, 8, 16 and 32 threads |
| `UNKNOWN`-state recovery | 80/80 scenario checks passed |
| Authorization security validation | 140/140 checks passed across seven rejection scenarios |

The concurrent stress test used a single process, one machine, SQLite and `MockCloud`. The recovery and authorization experiments also used simulated components. These results should not be interpreted as distributed-system guarantees or as a formal security audit.

### Repeated performance measurements

Ten repeated runs were performed. Each run used 500 latency samples and 100 rollback tests.

| Metric | Mean across 10 runs |
|---|---:|
| Verification latency | 5.96 ms |
| Per-run P95 latency (mean of run-level P95 values) | 8.59 ms |
| Database overhead | 12.38 ms |
| Sequential throughput | 80.22 transactions/s |
| 8-thread throughput | 93.90 transactions/s |

These are measurements from the stated local test setup. The P95 value is the mean of ten per-run P95 values, not a pooled percentile across all samples. Results will vary with hardware, database state, workload and environment.

Detailed reports are in [`results/`](results/), including the statistical summary and individual experiment summaries.

## Getting started on Windows

These instructions describe the local prototype setup. Use PowerShell from the project root—the folder containing `main.py`.

### 1. Create and activate a virtual environment

```powershell
py -3.12 -m venv venv
.\venv\Scripts\Activate.ps1
```

If PowerShell blocks activation in the current session:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy RemoteSigned
.\venv\Scripts\Activate.ps1
```

### 2. Install dependencies

```powershell
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 3. Configure environment variables

Copy the example file:

```powershell
Copy-Item .env.example .env
```

Edit `.env` locally and replace the placeholder secret with a long random value. **Do not commit `.env` or share its contents.** The repository's `.gitignore` excludes it.

### 4. Run tests

```powershell
python -m pytest tests -v
```

### 5. Run the demo

```powershell
python main.py demo
```

### 6. Run the backend API

```powershell
python main.py serve
```

When the server starts, open:

- API documentation: <http://127.0.0.1:8000/docs>
- Health endpoint: <http://127.0.0.1:8000/health>

### 7. Run the dashboard

In a second PowerShell window, activate the same virtual environment and run:

```powershell
streamlit run dashboard/app.py
```

The dashboard is normally available at <http://localhost:8501>.

### Other project commands

```powershell
python main.py init-db
python main.py reset-db
python main.py experiments
```

Check `python main.py --help` if the available commands differ in your checkout. Additional walkthroughs are available in [`docs/beginner_step_by_step.md`](docs/beginner_step_by_step.md) and [`docs/troubleshooting.md`](docs/troubleshooting.md).

## Research contribution and scope

CloudFence is an integration and evaluation of deterministic transaction-verification mechanisms for a checkpointed-agent replay scenario. Its research focus is the combination of schema-based semantic identity, persistent execution epochs, single-use authorization, transaction-state tracking and uncertain-outcome reconciliation in one prototype.

The individual building blocks are not claimed as wholly new inventions. The project should be assessed as a research prototype and implementation study, not as proof that the problem is solved for every agent or cloud service.

For the related-work discussion and novelty boundaries, see:

- [`docs/related_work_and_novelty_assessment.md`](docs/related_work_and_novelty_assessment.md)
- [`docs/prior_art_comparison.md`](docs/prior_art_comparison.md)
- [`docs/research_gaps.md`](docs/research_gaps.md)

## Limitations

- The agent and cloud provider are simulated in the reported experiments.
- The transaction ledger and experiments use local SQLite; the concurrency results are not distributed multi-node tests.
- No exactly-once guarantee is claimed for arbitrary external services. Real-world behavior depends on provider APIs, idempotency semantics, lookup consistency and integration design.
- The DynamoDB adapter and deployment notes have not been validated against a live AWS deployment.
- Docker configuration has not been validated in the reported experiment set.
- The prototype is not a formal cryptographic audit or penetration-tested security product.
- Hardware attestation and protection against a compromised host are outside the current implementation.
- The dashboard and API should receive deployment-specific authentication, authorization, transport-security and operational hardening before any real deployment.

## Repository map

```text
CloudFence-AI/
├── aws/
├── backend/
├── dashboard/
├── database/
├── diagrams/
├── docker/
├── docs/
├── examples/
├── experiments/
├── results/
├── screenshots/
├── scripts/
├── tests/
├── .env.example
├── main.py
├── demo.py
├── run_experiments.py
└── requirements.txt
```

## License

No open-source license is currently specified. Unless a license is added, standard copyright restrictions apply; do not assume the code is available for unrestricted reuse.

---

**CloudFence AI v1.0.0** — a college research prototype.
