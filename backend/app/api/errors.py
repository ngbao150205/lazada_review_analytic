"""Translate application failures once, without exposing internal diagnostics."""

import logging

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.errors import (
    ApplicationError,
    AuthenticationRequired,
    Conflict,
    InvalidInput,
    NotFound,
    RateLimited,
    UnprocessableInput,
    UpstreamUnavailable,
)
from app.security.auth import allowed_origins
from app.services.collection.crawler_client import CrawlerServiceError


logger = logging.getLogger(__name__)


def error_response(status_code, message, *, headers=None):
    return JSONResponse(
        status_code=status_code, content={"detail": message},
        headers={"Cache-Control": "no-store", **(headers or {})},
    )


async def application_error(request: Request, error: ApplicationError):
    headers = None
    if isinstance(error, AuthenticationRequired):
        status = 401
        headers = {"WWW-Authenticate": "Bearer"}
    elif isinstance(error, RateLimited):
        status = 429
        headers = {"Retry-After": str(error.retry_after)}
    elif isinstance(error, NotFound):
        status = 404
    elif isinstance(error, Conflict):
        status = 409
    elif isinstance(error, UnprocessableInput):
        status = 422
    elif isinstance(error, InvalidInput):
        status = 400
    elif isinstance(error, UpstreamUnavailable):
        status = 502
    else:
        status = 500
    if status >= 500:
        logger.error("%s %s failed", request.method, request.url.path, exc_info=error)
    return error_response(status, str(error), headers=headers)


async def crawler_error(request: Request, error: CrawlerServiceError):
    headers = {}
    if error.retry_after:
        headers["Retry-After"] = error.retry_after
    if error.error_code:
        headers["X-Crawl-Error-Code"] = error.error_code
    if error.status_code >= 500:
        logger.error("Crawler failed for %s %s", request.method, request.url.path, exc_info=error)
    return error_response(error.status_code, str(error), headers=headers)


async def unexpected_error(request: Request, error: Exception):
    # Do not log request bodies, query strings, cookies or authorization headers.
    logger.error("Unhandled failure for %s %s", request.method, request.url.path, exc_info=error)
    response = error_response(500, "Hệ thống chưa xử lý được yêu cầu. Vui lòng thử lại sau.")
    # Starlette's outer server-error handler runs outside CORSMiddleware.
    # Apply the same origin policy so the frontend can read this safe message.
    origin = request.headers.get("origin")
    if origin in allowed_origins():
        response.headers["Access-Control-Allow-Origin"] = origin
        response.headers["Access-Control-Allow-Credentials"] = "true"
        response.headers.add_vary_header("Origin")
    return response


def register_error_handlers(app: FastAPI):
    app.add_exception_handler(ApplicationError, application_error)
    app.add_exception_handler(CrawlerServiceError, crawler_error)
    app.add_exception_handler(Exception, unexpected_error)
