import logging
import uuid
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from sqlmodel import Session, select
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.config import settings
from app.database import create_db_and_tables, engine
from app.errors import http_error_handler, unhandled_error_handler, validation_error_handler
from app.models import User
from app.ratelimit import limiter
from app.routers import admin, ask, auth, documents, questions, reports
from app.security import hash_password

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")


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


app = FastAPI(title=settings.app_name, version="1.1.0",
              description="Orbit Labs Helpdesk production-style API", lifespan=lifespan)
app.add_exception_handler(StarletteHTTPException, http_error_handler)
app.add_exception_handler(RequestValidationError, validation_error_handler)
app.add_exception_handler(Exception, unhandled_error_handler)


@app.middleware("http")
async def rate_limit(request: Request, call_next):
    # Process-local limiter for the assignment demo (use Redis with multiple workers).
    if request.url.path.startswith("/v1/"):
        client_ip = request.client.host if request.client else "unknown"
        allowed, retry_after = limiter.check(client_ip, settings.rate_limit_per_minute)
        if not allowed:
            return JSONResponse(
                status_code=429,
                content={"error": {"status": 429, "message": "Rate limit exceeded",
                                   "request_id": getattr(request.state, "request_id", "unknown")}},
                headers={"Retry-After": str(retry_after)},
            )
    return await call_next(request)


# Added last, so it runs first (outermost) and every response gets an X-Request-ID.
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
        raise HTTPException(status_code=503, detail="Database is not ready")


for route in (auth.router, questions.router, documents.router, ask.router, reports.router, admin.router):
    app.include_router(route)
