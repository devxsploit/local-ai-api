from datetime import UTC, datetime
from typing import ClassVar

from sqlalchemy.orm import Mapped, mapped_column

from .database import Base


def timestamp():
    return datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")


class QAHistory(Base):
    # Preserve the existing table name, IDs and ISO timestamps.
    __tablename__ = "history"
    __table_args__: ClassVar = {"sqlite_autoincrement": True}
    id: Mapped[int] = mapped_column(primary_key=True)
    question: Mapped[str]
    answer: Mapped[str]
    created_at: Mapped[str] = mapped_column(default=timestamp)
    updated_at: Mapped[str] = mapped_column(default=timestamp, onupdate=timestamp)
