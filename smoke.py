"""Run against a real local model with a disposable database and two API processes."""

import os
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import httpx


@contextmanager
def server(db):
    process = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "main:app", "--port", "18081"],
        env={**os.environ, "DATABASE_PATH": str(db)},
    )
    try:
        with httpx.Client(
            base_url="http://127.0.0.1:18081", timeout=500, trust_env=False
        ) as api:
            for _ in range(100):
                if process.poll() is not None:
                    raise RuntimeError("Server failed to start")
                try:
                    api.get("/openapi.json").raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.2)
            yield api
    finally:
        if process.poll() is None:
            process.terminate()
            process.wait(timeout=10)


if __name__ == "__main__":
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "test.sqlite3"
        with server(db) as api:
            record = (
                api.post(
                    "/ai/ask",
                    json={"question": "What is 2 plus 2? Reply with a number."},
                )
                .raise_for_status()
                .json()
            )
            print(record, flush=True)
        with server(db) as api:
            assert api.get(f"/history/{record['id']}").json() == record
            print("Saved answer survived process restart.")
