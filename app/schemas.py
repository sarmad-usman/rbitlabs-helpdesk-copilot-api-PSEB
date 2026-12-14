from datetime import datetime
from pydantic import BaseModel, Field

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class QuestionCreate(BaseModel):
    title: str = Field(min_length=3, max_length=160)
    body: str = Field(min_length=3, max_length=5000)

class QuestionRead(BaseModel):
    id: int
    title: str
    body: str
    status: str
    owner: str
    created_at: datetime

class AskRequest(BaseModel):
    question: str = Field(min_length=3, max_length=2000)

class AskResponse(BaseModel):
    answer: str
    sources: list[str]

class JobRead(BaseModel):
    id: int
    job_type: str
    status: str
    idempotency_key: str
    result: str
    created_at: datetime
    finished_at: datetime | None = None
