# Beginner Step-by-Step Guide (Windows 10/11)

Folder names below assume the ZIP is `CloudFence_AI_v1.0.0.zip` in your **Downloads** folder.

## STEP 1 - Find the ZIP
Open **File Explorer** (Windows key + E) -> **Downloads** (left side). Look for `CloudFence_AI_v1.0.0.zip`. *Success:* you see it. *Problem:* use the search box top-right, or check your browser's download list (Ctrl+J).

## STEP 2 - Extract
Right-click the ZIP -> **Extract All...** -> choose `C:\Projects` (create it if needed) -> **Extract**. *Success:* folder `C:\Projects\CloudFence_AI` containing `README.md`, `main.py`, `backend`... *Problem:* if you see a folder inside a folder, open the inner one - the correct folder is the one that directly contains `main.py`. Avoid very long paths and OneDrive-synced folders.

## STEP 3 - Open in VS Code
Open VS Code -> **File -> Open Folder...** -> select `C:\Projects\CloudFence_AI` -> **Select Folder** -> "Yes, I trust the authors". *Success:* left panel shows the project files. Open a terminal: **Terminal -> New Terminal** (bottom panel; it should say PowerShell and end in `CloudFence_AI>`).

## STEP 4 - Check Python
Type in the VS Code terminal: `python --version`
*Expected:* `Python 3.10` or higher (e.g. `Python 3.12.3`). *Problem:* "not recognized" -> install Python from python.org, tick **Add python.exe to PATH**, close and reopen VS Code. Also try `py --version`.

## STEP 5 - Virtual environment
```
python -m venv venv
venv\Scripts\activate
```
*Success:* the prompt starts with `(venv)`. *Problem:* "running scripts is disabled" -> run `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, answer `Y`, then activate again. Alternative: use Command Prompt (cmd) and the same commands.

## STEP 6 - Install dependencies
`pip install -r requirements.txt` -> wait 1-3 minutes. *Success:* "Successfully installed fastapi ... streamlit ...". *Problem:* "pip not recognized" -> `python -m pip install -r requirements.txt`; network errors -> check your internet/proxy. (Shortcut for steps 5-7: double-click `scripts\setup.bat`.)

## STEP 7 - Initialize the database
`python main.py init-db` -> *Expected:* `Database ready: C:\Projects\CloudFence_AI\cloudfence.db`. A file `cloudfence.db` appears. *Problem:* "No module named ..." -> you forgot step 5 activation or step 6.

## STEP 8 - Start the backend
`python main.py serve` -> *Expected:* `Uvicorn running on http://127.0.0.1:8000`. Leave this terminal open. *Problem:* port in use -> `python main.py serve --port 8001`.

## STEP 9 - Swagger UI
Open a browser: `http://127.0.0.1:8000/docs`. Try: `GET /health` -> **Try it out -> Execute** -> `{"status":"ok"}`. Then:
1. `POST /authorize` body: `{"agent_id":"agent-1","request": <paste examples/normal_request.json>}` -> copy the returned token object.
2. `POST /execute` body: `{"agent_id":"agent-1","request": <same request>,"authorization": <token>,"agent_epoch":1}` -> `final_decision: EXECUTED`, `digest`, `receipt`.
*Problem:* 422 error -> JSON typo or missing field; read the message.

## STEP 10 - Dashboard
Open a **second** terminal (Terminal -> New Terminal, then `venv\Scripts\activate`). Run `python -m streamlit run dashboard\app.py`. Browser opens `http://localhost:8501`. *Success:* metrics and tabs. (First run may ask for an email: press Enter.) Press **Ctrl+C** to stop.

## STEP 11 - Run automated tests
New or free terminal (venv active): `python -m pytest tests -v`. *Expected:* all tests PASSED (about 41, plus 2 API tests when FastAPI is installed). *Problem:* failures -> copy the message; check you ran `reset-db` is NOT required (tests use temporary databases).

## STEP 12 - Simulate checkpoint restoration
Swagger: `POST /agents/agent-1/restore` -> `{"agent_id":"agent-1","epoch":2}`. Or terminal: `python main.py demo` (step 3 of the output).

## STEP 13 - Verify duplicate blocking
In Swagger authorize + execute `examples/duplicate_request.json` (different request_id REQ205, same project/region). *Expected:* `"decision":"BLOCKED_DUPLICATE"`. Check `GET /stats`: `cloud_resources` is still 1.

## STEP 14 - Verify authorization reuse prevention
Take the OLD token from step 9 and call `POST /execute` again with it (use `agent_epoch: 2`). *Expected:* `"decision":"REJECTED_AUTH"`, `"reason":"AUTH_CONSUMED"`. With `agent_epoch: 1` you get `REJECTED_STALE_EPOCH` first.

## STEP 15 - Reset and repeat
Stop the backend (Ctrl+C) and run `python main.py reset-db`, or call `POST /admin/reset`. Start again from step 8. To repeat all experiments: `python main.py experiments`.
