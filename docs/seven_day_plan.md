# Seven-Day Plan (8 stages over 7 days)

| Day | Stage(s) | Tasks | You finish when |
|---|---|---|---|
| 1 | 1 (research) + setup | Read `problem_statement.md`, `research_gaps.md`, `prior_art_comparison.md`; skim ACRFence abstract + intro; run `setup.bat`, `run_tests.bat`, `main.py demo` | Tests pass; you can explain the duplicate-request scenario |
| 2 | 2 (architecture, DB) | Read `architecture.md`, `database_design.md`, view diagrams; open `schema.sql` | You can draw the architecture from memory |
| 3 | 3 + 4 (canonicalizer, SHA-256) | Read `canonicalizer.py`, `digest_generator.py`; use Swagger `/canonicalize`; add a new schema field or operation | Same digest for REQ101/REQ205; different for Project B |
| 4 | 5 (epochs, authorization) | Read `epoch_manager.py`, `authorization.py`; run restore + replay in Swagger | You can explain stale epoch vs consumed token |
| 5 | 6 (ledger, UNKNOWN) | Read `transaction_ledger.py`, `recovery_manager.py`; run concurrency + recovery tests | You can explain BEGIN IMMEDIATE and UNKNOWN |
| 6 | 7 (dashboard, optional AWS) | Run dashboard; take screenshots; read `aws/` docs (do NOT deploy unless you have budget) | Screenshots saved in `screenshots/` |
| 7 | 8 (testing, report, demo) | `python main.py experiments`; fill report with YOUR numbers; rehearse `demo_script.md`; read `patent_directions.md` | Report + 10-minute demo ready |

If you fall behind: skip AWS and the optional DynamoDB; the local version already satisfies every required feature.
