"""Error catalogue (docs/07-fsd.md §5) and the single error response shape (docs/08 §4)."""

import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

log = logging.getLogger("meetwise.errors")

# User-facing messages. Keep in sync with docs/07-fsd.md §5.
MESSAGES: dict[str, str] = {
    "E-AUTH-01": "Email or password is incorrect.",
    "E-AUTH-02": "Please verify your email first.",
    "E-AUTH-03": "Too many attempts. Try again in a few minutes.",
    "E-AUTH-04": "Your session has expired. Please sign in again.",
    "E-AUTH-05": "Enter the code from your authenticator app to continue.",
    "E-AUTH-09": (
        "Confirm your age and accept the Privacy Notice to finish setting up your account."
    ),
    "E-UPL-01": (
        "This file type isn't supported. Use MP3, WAV or M4A audio, "
        "MP4, WebM, MOV or MKV video, or a TXT, DOCX, VTT or SRT transcript."
    ),
    "E-UPL-02": "This file is larger than {limit} MB.",
    "E-UPL-03": "Recordings can be up to {limit} minutes.",
    "E-UPL-04": "We couldn't read this file. It may be damaged.",
    "E-UPL-05": "You've used this month's processing minutes. They reset on {reset}.",
    "E-UPL-06": "This file was blocked by our malware scan.",
    "E-STT-01": "Transcription failed because of a service problem.",
    "E-STT-02": "Transcription is taking too long.",
    "E-STT-03": "We couldn't detect speech in this recording.",
    "E-AI-01": "We couldn't generate notes this time.",
    "E-AI-02": "The AI service is busy. We'll retry automatically.",
    "E-AI-03": "There isn't enough conversation to summarise.",
    "E-GEN-01": "Something went wrong. Reference: {request_id}.",
    "E-GEN-02": "We couldn't find that.",
    "E-GEN-03": "Some details are missing or invalid. Check them and try again.",
    "E-GEN-04": "This can't be done right now.",
    "E-GEN-05": "Too many requests. Try again in a few minutes.",
}


def message_for(code: str, **params: object) -> str:
    template = MESSAGES.get(code, MESSAGES["E-GEN-01"])
    try:
        return template.format(**params)
    except (KeyError, IndexError):
        return template


class AppError(Exception):
    """Raise anywhere in request handling; rendered as {"error": {...}}."""

    def __init__(
        self,
        code: str,
        status_code: int = 400,
        *,
        fields: list[str] | None = None,
        headers: dict[str, str] | None = None,
        **params: object,
    ) -> None:
        super().__init__(code)
        self.code = code
        self.status_code = status_code
        self.fields = fields
        self.headers = headers
        self.params = params


def not_found() -> AppError:
    """404 for unknown *and* foreign resources, so ownership is never leaked."""
    return AppError("E-GEN-02", 404)


def _request_id(request: Request) -> str:
    return str(getattr(request.state, "request_id", "-"))


def error_body(code: str, request_id: str, fields: list[str] | None = None, **params: object):
    body: dict[str, object] = {
        "code": code,
        "message": message_for(code, request_id=request_id, **params),
        "request_id": request_id,
    }
    if fields:
        body["fields"] = fields
    return {"error": body}


def install_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(AppError)
    async def _app_error(request: Request, exc: AppError) -> JSONResponse:
        rid = _request_id(request)
        return JSONResponse(
            error_body(exc.code, rid, exc.fields, **exc.params),
            status_code=exc.status_code,
            headers=exc.headers,
        )

    @app.exception_handler(RequestValidationError)
    async def _validation(request: Request, exc: RequestValidationError) -> JSONResponse:
        # Only field locations are returned/logged, never submitted values (may contain content).
        fields = sorted({".".join(str(p) for p in e["loc"][1:]) or "body" for e in exc.errors()})
        return JSONResponse(error_body("E-GEN-03", _request_id(request), fields), status_code=422)

    @app.exception_handler(StarletteHTTPException)
    async def _http(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = {401: "E-AUTH-04", 404: "E-GEN-02", 405: "E-GEN-04"}.get(exc.status_code, "E-GEN-01")
        return JSONResponse(error_body(code, _request_id(request)), status_code=exc.status_code)

    @app.exception_handler(Exception)
    async def _unexpected(request: Request, exc: Exception) -> JSONResponse:
        rid = _request_id(request)
        log.error("unhandled error", extra={"request_id": rid, "error_type": type(exc).__name__})
        return JSONResponse(error_body("E-GEN-01", rid), status_code=500)
