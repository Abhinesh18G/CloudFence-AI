# CloudFence AI v1.0.0

Schema-driven deterministic transaction verification and rollback protection for cloud-based AI agents (college project prototype).

## Quick start (Windows)
1. Extract the ZIP, open the folder in VS Code (the folder that contains `main.py`).
2. Double-click `scripts\setup.bat` (creates `venv`, installs packages, creates the database).
3. `scripts\run_tests.bat` -> all tests should pass.
4. `scripts\run_demo.bat` -> the whole story in the terminal.
5. `scripts\run_backend.bat` -> open http://127.0.0.1:8000/docs
6. `scripts\run_dashboard.bat` -> open http://localhost:8501

Full beginner instructions (15 steps): `docs/beginner_step_by_step.md`. Problems: `docs/troubleshooting.md`.

## Commands
`python main.py serve | init-db | reset-db | demo | experiments`

## What was actually tested when this package was built
* TESTED: core engine + 41 automated tests (stdlib `unittest`, also runs with pytest; 2 more API tests were skipped because FastAPI was unavailable), terminal demo, experiments script - executed in a sandbox with Python 3.12 on Linux.
* NOT EXECUTED in the sandbox (no internet, so packages could not be installed): FastAPI backend (`backend/api.py`), Streamlit dashboard (`dashboard/app.py`), API tests, Docker image, `.bat` files, DynamoDB adapter. They were syntax-checked and written against the tested core, but you may hit small bugs on first run - see troubleshooting and report them.
* Never run on Windows. Batch files are untested.

## Structure
`backend/` core modules + API; `database/` schema + helpers; `dashboard/` Streamlit; `tests/`; `examples/` sample requests; `docs/` documentation, report, patent directions, demo script; `diagrams/` PNGs (+ generator); `scripts/` .bat files; `docker/`; `aws/`; `results/` experiment output.

## Honest limitations
Software-only epochs; simulated agent and cloud; no exactly-once guarantee for arbitrary services; patent material is a research aid, not legal advice.
