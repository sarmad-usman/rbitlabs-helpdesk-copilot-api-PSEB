import logging

from fastapi import Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("orbit.errors")


def _request_id(request: Request) -> str:
    return getattr(request.state, "request_id", "unknown")


async def http_error_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"status": exc.status_code, "message": str(exc.detail),
                           "request_id": _request_id(request)}},
        headers=exc.headers,
    )


async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"status": 422, "message": "Request validation failed",
                           "details": jsonable_encoder(exc.errors()),
                           "request_id": _request_id(request)}},
    )


async def unhandled_error_handler(request: Request, exc: Exception):
    """Last resort: log the real error server side, return a generic message with the request id."""
    logger.exception("unhandled error (request_id=%s)", _request_id(request))
    return JSONResponse(
        status_code=500,
        content={"error": {"status": 500, "message": "Internal server error",
                           "request_id": _request_id(request)}},
    )
