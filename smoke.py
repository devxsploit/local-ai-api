"""Run a persistence check with a disposable database and two API processes."""

import argparse
import multiprocessing
import os
import socket
import tempfile
import time
from contextlib import contextmanager
from pathlib import Path

import httpx


def serve(db, port):
    import uvicorn

    os.environ["DATABASE_PATH"] = str(db)
    uvicorn.run("app.main:app", host="127.0.0.1", port=port)


@contextmanager
def server(db):
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port = probe.getsockname()[1]
    process = multiprocessing.get_context("spawn").Process(
        target=serve, args=(db, port)
    )
    process.start()
    try:
        with httpx.Client(
            base_url=f"http://127.0.0.1:{port}", timeout=500, trust_env=False
        ) as api:
            for _ in range(100):
                if not process.is_alive():
                    raise RuntimeError("Server failed to start")
                try:
                    api.get("/openapi.json").raise_for_status()
                    break
                except httpx.ConnectError:
                    time.sleep(0.2)
            else:
                raise RuntimeError("Server did not become ready")
            yield api
    finally:
        if process.is_alive():
            process.terminate()
        process.join(timeout=10)
        if process.is_alive():
            process.kill()
            process.join()
        process.close()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--crud-only", action="store_true", help="Skip Ollama")
    args = parser.parse_args()
    with tempfile.TemporaryDirectory() as folder:
        db = Path(folder) / "test.sqlite3"
        with server(db) as api:
            if args.crud_only:
                response = api.post(
                    "/history", json={"question": "2+2?", "answer": "4"}
                )
            else:
                response = api.post(
                    "/ai/ask",
                    json={"question": "What is 2 plus 2? Reply with a number."},
                )
            record = response.raise_for_status().json()
            path = f"/history/{record['id']}"
            print(record, flush=True)
        with server(db) as api:
            assert api.get(path).raise_for_status().json() == record
            assert record in api.get("/ai/history").raise_for_status().json()
            print("Saved answer survived process restart.")
            pair = {"question": "3+3?", "answer": "6"}
            assert api.put(path, json=pair).raise_for_status().json()["answer"] == "6"
            assert api.delete(path).status_code == 204
            assert api.get(path).status_code == 404
