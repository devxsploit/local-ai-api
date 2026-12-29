from datetime import datetime
from typing import Annotated

from fastapi import Path as PathParam
from pydantic import BaseModel, ConfigDict, Field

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
