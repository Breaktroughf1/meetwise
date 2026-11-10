"""Sentry scrubbing (R-8, CLAUDE.md rule 2): no transcript text, emails or tokens leave the API."""

import json

from app.core.observability import init_sentry, scrub_breadcrumb, scrub_event

TOKEN = "eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiIxIn0.sig"


def test_event_keeps_debug_info_but_drops_content() -> None:
    event = {
        "exception": {
            "values": [
                {
                    "type": "ValidationError",
                    "value": "1 validation error: input_value='Ravi: I will send the API spec'",
                    "stacktrace": {
                        "frames": [
                            {
                                "function": "analyze",
                                "lineno": 10,
                                "vars": {"transcript": "Ravi: secret"},
                                "context_line": "text = 'Ravi: secret'",
                            }
                        ]
                    },
                }
            ]
        },
        "request": {
            "url": "https://api.example/api/meetings/1?email=priya@example.com",
            "method": "POST",
            "data": {"text": "Priya: confidential"},
            "cookies": {"sb": "x"},
            "query_string": "email=priya@example.com",
            "headers": {"Authorization": f"Bearer {TOKEN}", "User-Agent": "UA", "Cookie": "sb=x"},
        },
        "user": {"id": "u-1", "email": "priya@example.com", "ip_address": "1.2.3.4"},
        "message": "Priya said something",
        "extra": {"meeting_id": "m-1", "transcript": "secret"},
        "breadcrumbs": {"values": [{"message": "Ravi: secret"}]},
    }
    out = scrub_event(event)
    blob = json.dumps(out)
    for leaked in ("Ravi", "Priya", "priya@example.com", TOKEN, "confidential", "1.2.3.4", "sb=x"):
        assert leaked not in blob, leaked
    exc = out["exception"]["values"][0]
    assert exc["type"] == "ValidationError" and exc["value"] == "[redacted]"
    assert exc["stacktrace"]["frames"][0]["function"] == "analyze"  # still debuggable
    assert out["request"]["headers"] == {"User-Agent": "UA"}
    assert out["request"]["url"] == "https://api.example/api/meetings/1"
    assert out["user"] == {"id": "u-1"}
    assert out["extra"] == {"meeting_id": "m-1"}


def test_breadcrumbs_keep_only_http_calls_without_queries() -> None:
    assert scrub_breadcrumb({"category": "log", "message": "Ravi: secret"}) is None
    crumb = scrub_breadcrumb(
        {
            "category": "httplib",
            "type": "http",
            "timestamp": 1,
            "data": {
                "method": "POST",
                "url": "https://api.assemblyai.com/v2/x?k=1",
                "status_code": 500,
                "body": "Ravi: secret",
            },
        }
    )
    assert crumb == {
        "category": "httplib",
        "type": "http",
        "timestamp": 1,
        "data": {"method": "POST", "url": "https://api.assemblyai.com/v2/x", "status_code": 500},
    }


def test_sentry_is_off_without_dsn() -> None:
    assert init_sentry("", "test", "0.1.0") is False


def test_real_sdk_pipeline_sends_no_content(auth_header) -> None:
    """A crash in a request, through the real SDK + FastAPI integration, to a fake transport."""
    import sentry_sdk
    from fastapi import Request
    from fastapi.testclient import TestClient
    from sentry_sdk.transport import Transport

    from app.main import create_app

    sent: list[str] = []

    class Capture(Transport):
        def capture_envelope(self, envelope) -> None:
            sent.append(envelope.serialize().decode("utf-8", "replace"))

    try:
        init_sentry("https://public@o0.ingest.sentry.io/0", "test", "0.1.0", transport=Capture())
        app = create_app()

        @app.post("/api/_crash")
        async def crash(request: Request) -> None:
            transcript = (await request.json())["text"]  # local variable with content
            raise ValueError(f"could not parse {transcript} for priya@example.com")

        client = TestClient(app, raise_server_exceptions=False)
        res = client.post(
            "/api/_crash?email=priya@example.com",
            json={"text": "Ravi: secret plan"},
            headers=auth_header("00000000-0000-0000-0000-000000000001"),
        )
        assert res.status_code == 500
        sentry_sdk.flush()
    finally:
        sentry_sdk.init()  # disable the client again
    assert sent, "an event should have been captured"
    payload = "\n".join(sent)
    assert "ValueError" in payload  # useful for debugging
    for leaked in ("secret plan", "Ravi", "priya@example.com", "Bearer ", "eyJ"):
        assert leaked not in payload, leaked
