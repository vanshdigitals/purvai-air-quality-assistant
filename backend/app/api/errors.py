"""Centralized API error envelope handlers matching docs/API.md."""

from fastapi import FastAPI, HTTPException, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from slowapi.errors import RateLimitExceeded

RATE_LIMIT_RETRY_AFTER_S = "60"

STATUS_CODE_MAP: dict[int, str] = {
    status.HTTP_400_BAD_REQUEST: "BAD_REQUEST",
    status.HTTP_404_NOT_FOUND: "NOT_FOUND",
    status.HTTP_409_CONFLICT: "CONFLICT",
    status.HTTP_413_CONTENT_TOO_LARGE: "PAYLOAD_TOO_LARGE",
    status.HTTP_422_UNPROCESSABLE_CONTENT: "VALIDATION_ERROR",
    status.HTTP_429_TOO_MANY_REQUESTS: "RATE_LIMIT_EXCEEDED",
    status.HTTP_500_INTERNAL_SERVER_ERROR: "INTERNAL_ERROR",
    status.HTTP_502_BAD_GATEWAY: "PROVIDER_UNAVAILABLE",
    status.HTTP_503_SERVICE_UNAVAILABLE: "SERVICE_UNAVAILABLE",
}


class ApiStatusError(Exception):
    """Application-level HTTP error with explicit docs/API.md error code."""

    def __init__(self, status_code: int, code: str, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message


def get_request_id(request: Request) -> str:
    """Extract request ID set by RequestContextMiddleware."""
    return str(getattr(request.state, "request_id", "r-unknown"))


def error_payload(code: str, message: str, request_id: str) -> dict[str, dict[str, str]]:
    """Build standard API.md error response dictionary."""
    return {"error": {"code": code, "message": message, "request_id": request_id}}


async def _api_status_error_handler(request: Request, exc: ApiStatusError) -> JSONResponse:
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(exc.code, exc.message, get_request_id(request)),
    )


async def _http_exception_handler(request: Request, exc: HTTPException) -> JSONResponse:
    code = STATUS_CODE_MAP.get(exc.status_code, f"HTTP_{exc.status_code}")
    detail = exc.detail if isinstance(exc.detail, str) else "Request failed"
    return JSONResponse(
        status_code=exc.status_code,
        content=error_payload(code, detail, get_request_id(request)),
        headers=dict(exc.headers) if exc.headers else None,
    )


async def _validation_exception_handler(
    request: Request, exc: RequestValidationError
) -> JSONResponse:
    errors = exc.errors()
    if errors:
        first = errors[0]
        loc = ".".join(str(part) for part in first.get("loc", ()))
        msg = str(first.get("msg", "Validation failed"))
        message = f"{loc}: {msg}" if loc else msg
    else:
        message = "Validation failed"
    return JSONResponse(
        status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
        content=error_payload("VALIDATION_ERROR", message, get_request_id(request)),
    )


def _rate_limit_handler(request: Request, _exc: RateLimitExceeded) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_429_TOO_MANY_REQUESTS,
        content=error_payload(
            "RATE_LIMIT_EXCEEDED",
            "Too many requests. Please try again shortly.",
            get_request_id(request),
        ),
        headers={"Retry-After": RATE_LIMIT_RETRY_AFTER_S},
    )


async def _unhandled_exception_handler(request: Request, _exc: Exception) -> JSONResponse:
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content=error_payload(
            "INTERNAL_ERROR",
            "An unexpected internal error occurred.",
            get_request_id(request),
        ),
    )


def register_exception_handlers(app: FastAPI) -> None:
    """Register global exception handlers returning uniform JSON error envelopes."""
    app.add_exception_handler(ApiStatusError, _api_status_error_handler)  # type: ignore[arg-type]
    app.add_exception_handler(HTTPException, _http_exception_handler)  # type: ignore[arg-type]
    app.add_exception_handler(
        RequestValidationError,
        _validation_exception_handler,  # type: ignore[arg-type]
    )
    app.add_exception_handler(RateLimitExceeded, _rate_limit_handler)  # type: ignore[arg-type]
    app.add_exception_handler(Exception, _unhandled_exception_handler)
