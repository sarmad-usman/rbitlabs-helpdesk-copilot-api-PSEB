from fastapi import Request
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException

async def http_error_handler(request: Request, exc: StarletteHTTPException):
    return JSONResponse(
        status_code=exc.status_code,
        content={"error": {"status": exc.status_code, "message": str(exc.detail),
                           "request_id": getattr(request.state, "request_id", "unknown")}},
        headers=exc.headers,
    )

async def validation_error_handler(request: Request, exc: RequestValidationError):
    return JSONResponse(
        status_code=422,
        content={"error": {"status": 422, "message": "Request validation failed",
                           "details": exc.errors(),
                           "request_id": getattr(request.state, "request_id", "unknown")}},
    )
