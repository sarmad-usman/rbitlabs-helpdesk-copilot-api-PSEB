from datetime import datetime, timezone
from typing import Optional
from sqlmodel import SQLModel, Field

def utcnow():
    return datetime.now(timezone.utc)

class User(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    username: str = Field(index=True, unique=True)
    password_hash: str
    role: str = "Reader"

class Question(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    title: str
    body: str
    status: str = "open"
    owner: str = Field(index=True)
    created_at: datetime = Field(default_factory=utcnow)

class Document(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    original_name: str
    stored_name: str = Field(index=True, unique=True)
    content: str = ""
    uploaded_by: str
    created_at: datetime = Field(default_factory=utcnow)

class Job(SQLModel, table=True):
    id: Optional[int] = Field(default=None, primary_key=True)
    job_type: str = "report"
    status: str = "queued"
    idempotency_key: str = Field(index=True, unique=True)
    result: str = ""
    created_at: datetime = Field(default_factory=utcnow)
    finished_at: Optional[datetime] = None
