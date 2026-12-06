"""HTTP API: POST <epoch_path> converts an ISO-8601 date to a Unix epoch (seconds)."""

import json
from datetime import UTC, datetime, timedelta

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from epoch_service.config import Config

UNIX_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)


class ApiError(Exception):
    def __init__(self, status_code: int, message: str):
        self.status_code = status_code
        self.message = message


def error(status_code: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status_code, content={"error": message})


def parse_date(body: bytes) -> datetime:
    try:
        payload = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError):
        raise ApiError(400, "Request body is not valid JSON")

    if not isinstance(payload, dict) or "date" not in payload:
        raise ApiError(400, "Request body must be a JSON object with a 'date' field")

    value = payload["date"]
    if not isinstance(value, str):
        raise ApiError(400, "'date' must be a string in ISO-8601 format")

    try:
        date = datetime.fromisoformat(value)
    except ValueError:
        raise ApiError(400, f"'date' is not a valid ISO-8601 date: {value!r}")

    # A date without timezone does not map to a single epoch: refuse to guess.
    if date.tzinfo is None:
        raise ApiError(400, f"'date' must include a timezone, e.g. 'Z' or '+02:00': {value!r}")
    return date


def to_epoch(date: datetime) -> int:
    # Floor division on timedelta is exact and drops any fraction of a second.
    return (date - UNIX_EPOCH) // timedelta(seconds=1)


def create_app(config: Config) -> FastAPI:
    app = FastAPI(title="epoch-service")

    @app.exception_handler(ApiError)
    async def api_error_handler(_: Request, exc: ApiError) -> JSONResponse:
        return error(exc.status_code, exc.message)

    # Unknown path (404), wrong method (405), etc.: same {"error": ...} shape.
    @app.exception_handler(StarletteHTTPException)
    async def http_error_handler(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        return error(exc.status_code, str(exc.detail))

    @app.post(config.epoch_path)
    async def epoch(request: Request) -> dict:
        content_type = request.headers.get("content-type", "")
        if content_type.split(";")[0].strip().lower() != "application/json":
            raise ApiError(415, "Content-Type must be application/json")
        return {"epoch": to_epoch(parse_date(await request.body()))}

    @app.get(config.health_path)
    async def health() -> dict:
        return {"status": "ok"}

    return app
