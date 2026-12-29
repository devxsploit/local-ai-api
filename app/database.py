import os
from pathlib import Path

from sqlalchemy import URL, create_engine
from sqlalchemy.orm import DeclarativeBase, Session


class Base(DeclarativeBase):
    pass


default_path = Path(__file__).resolve().parent.parent / "history.sqlite3"
path = Path(os.getenv("DATABASE_PATH", str(default_path))).expanduser()
engine = create_engine(
    URL.create("sqlite", database=str(path)), connect_args={"check_same_thread": False}
)


def get_db():
    with Session(engine, expire_on_commit=False) as session:
        yield session
