"""CloudFence AI v1.0.0 - command line entry point.

  python main.py serve         start the FastAPI backend  (http://127.0.0.1:8000/docs)
  python main.py init-db       create the database
  python main.py reset-db      delete and recreate the database
  python main.py demo          run the full demo in the terminal (no server needed)
  python main.py experiments   run the 100-rollback experiment + performance measurements
"""
import argparse
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def load_env():
    """Tiny .env loader (so you don't need extra packages)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")
    if os.path.exists(path):
        for line in open(path, encoding="utf-8"):
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())


def main():
    load_env()
    p = argparse.ArgumentParser(description="CloudFence AI")
    p.add_argument("command", choices=["serve", "init-db", "reset-db", "demo", "experiments"])
    p.add_argument("--host", default="127.0.0.1")
    p.add_argument("--port", type=int, default=8000)
    a = p.parse_args()
    from database import database
    if a.command == "init-db":
        database.init_db()
        print("Database ready:", os.path.abspath(database.default_db_path()))
    elif a.command == "reset-db":
        database.reset_db()
        print("Database reset:", os.path.abspath(database.default_db_path()))
    elif a.command == "serve":
        import uvicorn
        uvicorn.run("backend.api:app", host=a.host, port=a.port, reload=False)
    elif a.command == "demo":
        import demo
        demo.run()
    elif a.command == "experiments":
        import run_experiments
        run_experiments.run()


if __name__ == "__main__":
    main()
