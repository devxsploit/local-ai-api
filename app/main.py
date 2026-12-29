from contextlib import asynccontextmanager
from typing import Annotated

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.responses import JSONResponse, RedirectResponse, Response
from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from . import ai, database
from .models import QAHistory
from .schemas import Pair, Question, Record, RecordId

DB = Annotated[Session, Depends(database.get_db)]


@asynccontextmanager
async def lifespan(app):
    database.Base.metadata.create_all(database.engine)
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


@app.exception_handler(SQLAlchemyError)
async def storage_error(request: Request, exc: SQLAlchemyError):
    return JSONResponse({"detail": "Database operation failed."}, status_code=500)


@app.get("/health", tags=["Service"])
def health():
    return {"status": "ok"}


def find(db, id):
    row = db.get(QAHistory, id)
    if row is None:
        raise HTTPException(404, "Record not found.")
    return row


def save(db, pair):
    row = QAHistory(**pair.model_dump())
    db.add(row)
    db.commit()
    return row


@app.post("/history", status_code=201, tags=["History"])
def create(pair: Pair, db: DB) -> Record:
    return save(db, pair)


@app.get("/history", tags=["History"])
def history(
    db: DB,
    limit: int | None = Query(None, ge=1, le=100),
    offset: int = Query(0, ge=0, le=2**63 - 1),
) -> list[Record]:
    return db.scalars(
        select(QAHistory).order_by(QAHistory.id.desc()).offset(offset).limit(limit)
    ).all()


@app.get("/history/{id}", tags=["History"])
def read(id: RecordId, db: DB) -> Record:
    return find(db, id)


@app.put("/history/{id}", tags=["History"])
def update(id: RecordId, pair: Pair, db: DB) -> Record:
    row = find(db, id)
    row.question, row.answer = pair.question, pair.answer
    db.commit()
    return row


@app.delete("/history/{id}", status_code=204, tags=["History"])
def delete(id: RecordId, db: DB):
    db.delete(find(db, id))
    db.commit()


@app.post("/ai/ask", tags=["Local AI"])
def ask(body: Question, db: DB) -> Record:
    answer = ai.ask_model(body.question)
    return save(db, Pair(question=body.question, answer=answer))


@app.get("/ai/history", tags=["Local AI"])
def saved_questions(db: DB) -> list[Record]:
    """All saved Q&A pairs, including manual entries, newest first."""
    return db.scalars(select(QAHistory).order_by(QAHistory.id.desc())).all()
