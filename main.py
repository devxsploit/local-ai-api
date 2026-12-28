import os
import sqlite3
from contextlib import asynccontextmanager, closing, contextmanager
from datetime import datetime
from pathlib import Path
from typing import Annotated

import httpx
from fastapi import FastAPI, HTTPException, Query, Request
from fastapi import Path as PathParam
from fastapi.responses import JSONResponse, RedirectResponse, Response
from pydantic import BaseModel, ConfigDict, Field

DEFAULT_DB = Path(__file__).resolve().with_name("history.sqlite3")
DB = Path(os.getenv("DATABASE_PATH", str(DEFAULT_DB))).expanduser()
MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:1b")


RecordId = Annotated[int, PathParam(ge=1, le=2**63 - 1)]


class Question(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)


class Pair(Question):
    answer: str = Field(min_length=1, max_length=32000)


class Record(Pair):
    id: int
    created_at: datetime
    updated_at: datetime


@contextmanager
def database():
    with closing(sqlite3.connect(DB)) as db, db:
        db.row_factory = sqlite3.Row
        yield db


@asynccontextmanager
async def lifespan(app):
    with database() as db:
        db.execute("""CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            question TEXT NOT NULL, answer TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now')),
            updated_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%fZ','now'))
        )""")
    yield


app = FastAPI(
    title="Local Q&A API",
    version="1.0.0",
    lifespan=lifespan,
    description="Ask local Llama a question, then use the returned ID to manage the stored Q&A.",
)


@app.get("/", include_in_schema=False)
def home():
    return RedirectResponse("/docs")


@app.get("/favicon.ico", include_in_schema=False)
def favicon():
    return Response(status_code=204)


@app.exception_handler(sqlite3.Error)
async def storage_error(request: Request, exc: sqlite3.Error):
    return JSONResponse({"detail": "Database operation failed."}, status_code=500)


def require_row(row):
    if row is None:
        raise HTTPException(404, "Record not found.")
    return dict(row)


def save(pair: Pair):
    with database() as db:
        return dict(
            db.execute(
                "INSERT INTO history(question,answer) VALUES (?,?) RETURNING *",
                (pair.question, pair.answer),
            ).fetchone()
        )


@app.post("/history", status_code=201, tags=["History"])
def create(pair: Pair) -> Record:
    return save(pair)


@app.get("/history", tags=["History"])
def history(
    limit: int = Query(50, ge=1, le=100), offset: int = Query(0, ge=0, le=2**63 - 1)
) -> list[Record]:
    with database() as db:
        rows = db.execute(
            "SELECT * FROM history ORDER BY id DESC LIMIT ? OFFSET ?", (limit, offset)
        )
        return [dict(row) for row in rows]


@app.get("/history/{id}", tags=["History"])
def read(id: RecordId) -> Record:
    with database() as db:
        return require_row(
            db.execute("SELECT * FROM history WHERE id=?", (id,)).fetchone()
        )


@app.put("/history/{id}", tags=["History"])
def update(id: RecordId, pair: Pair) -> Record:
    with database() as db:
        return require_row(
            db.execute(
                """
            UPDATE history SET question=?, answer=?,
            updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE id=? RETURNING *
        """,
                (pair.question, pair.answer, id),
            ).fetchone()
        )


@app.delete("/history/{id}", status_code=204, tags=["History"])
def delete(id: RecordId):
    with database() as db:
        if not db.execute("DELETE FROM history WHERE id=?", (id,)).rowcount:
            raise HTTPException(404, "Record not found.")


@app.post("/ai/ask", tags=["Local AI"])
def ask(body: Question) -> Record:
    """Generate one answer locally and commit the complete pair before returning it."""
    try:
        for budget in (1024, 2048):
            response = httpx.post(
                "http://127.0.0.1:11434/api/generate",
                json={
                    "model": MODEL,
                    "prompt": body.question,
                    "stream": False,
                    "options": {"num_predict": budget},
                },
                timeout=httpx.Timeout(240, connect=5),
                trust_env=False,
            )
            if response.status_code == 404:
                raise HTTPException(
                    503, f"Install the local model with ollama pull {MODEL}"
                )
            response.raise_for_status()
            data = response.json()
            if data["done"] is not True:
                raise ValueError
            if data.get("done_reason") != "length":
                break
        else:
            raise HTTPException(
                502,
                "Answer reached the length limit. Ask for a shorter answer. Nothing saved.",
            )
        pair = Pair(question=body.question, answer=data["response"])
    except httpx.TimeoutException:
        raise HTTPException(504, "Local generation timed out.")
    except httpx.RequestError:
        raise HTTPException(503, "Check that Ollama is running locally.")
    except (httpx.HTTPStatusError, KeyError, TypeError, ValueError):
        raise HTTPException(502, "Ollama returned an invalid response.")
    return save(pair)


if __name__ == "__main__":
    import argparse

    import uvicorn

    parser = argparse.ArgumentParser(description="Start the local Q&A API")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()
    uvicorn.run(app, host="127.0.0.1", port=args.port)
