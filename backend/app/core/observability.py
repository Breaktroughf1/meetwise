"""Error reporting with Sentry (follow-up R-8). Off unless SENTRY_DSN is set.

CLAUDE.md rule 2: never send transcript text, notes, emails or tokens. Sentry only receives
exception types, stack frames without local variables, the route, and a pseudonymous user id.
Exception messages are redacted (third-party errors such as validation errors can echo input).
"""

import re
from typing import Any

EMAIL = re.compile(r"[\w.+-]+@[\w-]+\.[\w.-]+")
JWT = re.compile(r"eyJ[\w-]+\.[\w-]+\.[\w-]*")
SAFE_HEADERS = {"user-agent", "content-type", "content-length", "x-request-id"}
SAFE_LOG_KEYS = {"request_id", "meeting_id", "stage", "error_code", "error_type", "status_code"}


def _clean_text(value: str) -> str:
    return JWT.sub("[token]", EMAIL.sub("[email]", value))


def scrub_event(event: dict[str, Any], _hint: dict[str, Any] | None = None) -> dict[str, Any]:
    """before_send: keep what is needed to debug, drop anything that could carry content."""
    for exc in (event.get("exception") or {}).get("values") or []:
        exc["value"] = "[redacted]"
        for frame in (exc.get("stacktrace") or {}).get("frames") or []:
            frame.pop("vars", None)
            frame.pop("pre_context", None)
            frame.pop("post_context", None)
            frame.pop("context_line", None)
    request = event.get("request")
    if isinstance(request, dict):
        for key in ("data", "cookies", "query_string", "env"):
            request.pop(key, None)
        headers = request.get("headers") or {}
        request["headers"] = {k: v for k, v in headers.items() if k.lower() in SAFE_HEADERS}
        if "url" in request:
            request["url"] = _clean_text(str(request["url"]).split("?", 1)[0])
    if isinstance(event.get("user"), dict):
        event["user"] = {k: v for k, v in event["user"].items() if k == "id"}
    if "logentry" in event:
        event["logentry"] = {"message": "[redacted]"}
    if "message" in event:
        event["message"] = "[redacted]"
    extra = event.get("extra")
    if isinstance(extra, dict):
        event["extra"] = {k: v for k, v in extra.items() if k in SAFE_LOG_KEYS}
    event.pop("breadcrumbs", None)  # breadcrumbs are filtered on the way in; drop leftovers
    return event


def scrub_breadcrumb(crumb: dict[str, Any], _hint: dict[str, Any] | None = None):
    """before_breadcrumb: keep outbound HTTP calls (method, host/path, status) only."""
    if crumb.get("category") not in ("httplib", "http"):
        return None
    data = crumb.get("data") or {}
    url = str(data.get("url", "")).split("?", 1)[0]
    return {
        "category": crumb.get("category"),
        "type": crumb.get("type"),
        "timestamp": crumb.get("timestamp"),
        "data": {
            "method": data.get("method"),
            "url": _clean_text(url),
            "status_code": data.get("status_code"),
        },
    }


def init_sentry(dsn: str, environment: str, release: str, *, transport: Any = None) -> bool:
    if not dsn:
        return False
    import sentry_sdk

    sentry_sdk.init(
        dsn=dsn,
        environment=environment,
        release=f"meetwise-api@{release}",
        send_default_pii=False,
        include_local_variables=False,
        include_source_context=False,
        max_request_body_size="never",
        max_breadcrumbs=30,
        traces_sample_rate=0.0,
        before_send=scrub_event,  # type: ignore[arg-type]
        before_breadcrumb=scrub_breadcrumb,  # type: ignore[arg-type]
        transport=transport,
    )
    return True
