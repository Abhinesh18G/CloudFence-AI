# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `python` not recognized | Python not installed / not in PATH | Install from python.org, tick "Add to PATH", reopen terminal; try `py` |
| `Activate.ps1 cannot be loaded` | PowerShell policy | `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` or use cmd |
| `ModuleNotFoundError: backend` | Running from wrong folder | `cd` into the folder that contains `main.py` |
| `ModuleNotFoundError: fastapi` | venv not active / not installed | `venv\Scripts\activate` then `pip install -r requirements.txt` |
| `database is locked` | Another program holds the DB | Close DB viewers; stop duplicate servers; wait and retry |
| Port 8000 busy | Another process | `python main.py serve --port 8001` |
| Dashboard shows nothing | Different DB file | Start API and dashboard from the same folder; check `CLOUDFENCE_DB` |
| Every request says AUTH_* error | Token reused / agent mismatch / epoch changed | Call `/authorize` again right before `/execute`, same agent_id |
| STALE_EPOCH | You passed an old `agent_epoch` | Use `GET /agents/{id}/epoch` and pass that number, or omit the field |
| Tests fail after editing code | Your change | Run one file: `python -m pytest tests/test_digest.py -v` |
| pip install fails | No internet / proxy | Check connection; the core tests need no packages: `python -m unittest discover -s tests -t .` |
