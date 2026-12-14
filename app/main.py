import uuid
import time
from collections import defaultdict, deque
from threading import Lock
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
from sqlmodel import Session, select
from app.config import settings
from app.database import create_db_and_tables, engine
from app.models import User
from app.security import hash_password
from app.errors import http_error_handler, validation_error_handler
from app.routers import auth, questions, documents, ask, reports, admin

@asynccontextmanager
async def lifespan(app: FastAPI):
    create_db_and_tables()
    with Session(engine) as session:
        demo_users = [
            ("admin", "AdminPass123!", "Admin"),
            ("editor", "EditorPass123!", "Editor"),
            ("reader", "ReaderPass123!", "Reader"),
        ]
        for username, password, role in demo_users:
            if not session.exec(select(User).where(User.username == username)).first():
                session.add(User(username=username, password_hash=hash_password(password), role=role))
        session.commit()
    yield

app = FastAPI(title=settings.app_name, version="1.0.0", description="Orbit Labs Helpdesk production-style API", lifespan=lifespan)
app.add_exception_handler(StarletteHTTPException, http_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)

_rate_events = defaultdict(deque)
_rate_lock = Lock()

@app.middleware("http")
async def rate_limit(request: Request, call_next):
    # A small process-local limiter for the assignment demo.
    if request.url.path.startswith("/v1/"):
        client_ip = request.client.host if request.client else "unknown"
        now = time.monotonic()
        with _rate_lock:
            events = _rate_events[client_ip]
            while events and now - events[0] >= 60:
                events.popleft()
            if len(events) >= settings.rate_limit_per_minute:
                from fastapi.responses import JSONResponse
                return JSONResponse(
                    status_code=429,
                    content={"error": {"status": 429, "message": "Rate limit exceeded",
                                       "request_id": request.headers.get("X-Request-ID", "not-assigned")}},
                    headers={"Retry-After": "60"},
                )
            events.append(now)
    return await call_next(request)

@app.middleware("http")
async def request_context(request: Request, call_next):
    request_id = request.headers.get("X-Request-ID") or str(uuid.uuid4())
    request.state.request_id = request_id
    response = await call_next(request)
    response.headers["X-Request-ID"] = request_id
    return response

@app.get("/health", tags=["operations"])
def health():
    return {"status": "ok", "service": settings.app_name}

@app.get("/ready", tags=["operations"])
def ready():
    try:
        with Session(engine) as session:
            session.exec(select(User).limit(1)).all()
        return {"status": "ready", "database": "connected"}
    except Exception:
        from fastapi import HTTPException
        raise HTTPException(status_code=503, detail="Database is not ready")

for route in (auth.router, questions.router, documents.router, ask.router, reports.router, admin.router):
    app.include_router(route)
