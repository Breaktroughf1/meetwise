#!/usr/bin/env python3
"""Post-deploy HTTP checks for the API and the frontend (follow-up R-9). Standard library only.

    python3 scripts/check_deploy.py --api https://meetwise-api.onrender.com --web https://meetwise.vercel.app
    python3 scripts/check_deploy.py --api http://localhost:8000 --web http://localhost:5173 --dev

Exits non-zero if any check fails. Sends no credentials and creates no data.
"""

import argparse
import json
import sys
import urllib.error
import urllib.request

RESULTS: list[tuple[bool, str]] = []


def request(url: str, method: str = "GET", headers: dict[str, str] | None = None):
    if not url.startswith(("http://", "https://")):
        raise SystemExit(f"refusing non-HTTP URL: {url}")
    req = urllib.request.Request(url, method=method, headers=headers or {})  # noqa: S310 (scheme checked)
    try:
        with urllib.request.urlopen(req, timeout=20) as res:  # noqa: S310
            return res.status, {k.lower(): v for k, v in res.headers.items()}, res.read()
    except urllib.error.HTTPError as err:
        return err.code, {k.lower(): v for k, v in err.headers.items()}, err.read()


def origin(url: str) -> str:
    scheme, _, rest = url.partition("://")
    return f"{scheme}://{rest.split('/', 1)[0]}"


def check(ok: bool, label: str) -> None:
    RESULTS.append((ok, label))


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--api", required=True)
    ap.add_argument("--web", required=True)
    ap.add_argument(
        "--dev", action="store_true", help="skip production-only checks (https, HSTS, docs)"
    )
    args = ap.parse_args()
    api, web = args.api.rstrip("/"), args.web.rstrip("/")

    status, headers, body = request(f"{api}/api/health")
    health = json.loads(body or b"{}") if status == 200 else {}
    check(status == 200 and health.get("status") == "ok", "API health is ok")
    check(health.get("dependencies", {}).get("database") == "ok", "API reaches the database")
    # A bare "nginx" (server_tokens off, single-origin proxy) reveals no version or app stack.
    check(headers.get("server", "") in ("", "nginx"), "API sends no server version banner")
    for name, expected in [
        ("content-security-policy", "default-src 'none'"),
        ("x-content-type-options", "nosniff"),
        ("x-frame-options", "DENY"),
        ("cache-control", "no-store"),
    ]:
        check(expected in headers.get(name, ""), f"API header {name}")

    status, _, body = request(f"{api}/api/meetings")
    check(status == 401 and b"E-AUTH-04" in body, "API rejects unauthenticated requests (401)")
    status, _, _ = request(f"{api}/api/meetings", headers={"Authorization": "Bearer x.y.z"})
    check(status == 401, "API rejects a forged token")

    status, headers, _ = request(
        f"{api}/api/meetings",
        "OPTIONS",
        {"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"},
    )
    check("access-control-allow-origin" not in headers, "CORS refuses a foreign origin")
    status, headers, _ = request(
        f"{api}/api/meetings", "OPTIONS", {"Origin": web, "Access-Control-Request-Method": "POST"}
    )
    check(headers.get("access-control-allow-origin") == web, "CORS allows the frontend origin")

    status, headers, body = request(f"{web}/")
    csp = headers.get("content-security-policy", "")
    check(status == 200 and b'id="root"' in body, "frontend serves the app")
    check(
        "script-src 'self'" in csp and "require-trusted-types-for 'script'" in csp,
        "frontend CSP with Trusted Types",
    )
    web_health = request(f"{web}/api/health")
    proxied = web_health[0] == 200 and web_health[2].startswith(b"{")  # JSON, not the SPA fallback
    same_origin = origin(api) == origin(web) or proxied
    if same_origin:
        # Single origin (Docker web nginx proxies /api and /auth/v1): nothing else may be allowed.
        connect = next((d for d in csp.split(";") if d.strip().startswith("connect-src")), "")
        extra = [src for src in connect.split()[1:] if src != "'self'" and "sentry.io" not in src]
        check("'self'" in connect and not extra, "frontend CSP connects to its own origin only")
        check(request(f"{web}/auth/v1/health")[0] == 200, "web origin proxies the auth service")
    else:
        check(
            api.split("://", 1)[-1].split("/")[0] in csp or "*.onrender.com" in csp,
            "frontend CSP allows the API host",
        )
    status, _, body = request(f"{web}/meetings/some-id")
    check(status == 200 and b'id="root"' in body, "frontend SPA routes resolve")

    if not args.dev:
        connect = next((d for d in csp.split(";") if d.strip().startswith("connect-src")), "")
        check(
            "*" not in connect and ".invalid" not in connect,
            "frontend CSP lists exact hosts (no wildcards or placeholders)",
        )
        check(api.startswith("https://") and web.startswith("https://"), "both served over https")
        check(
            "max-age" in request(f"{api}/api/health")[1].get("strict-transport-security", ""),
            "API sends HSTS",
        )
        web_headers = request(f"{web}/")[1]
        check("max-age" in web_headers.get("strict-transport-security", ""), "frontend sends HSTS")
        for path in ("/docs", "/openapi.json"):
            check(request(f"{api}{path}")[0] == 404, f"API {path} disabled in production")

    for ok, label in RESULTS:
        print(f"{'PASS' if ok else 'FAIL'}  {label}")
    failed = sum(not ok for ok, _ in RESULTS)
    print(f"\n{len(RESULTS) - failed}/{len(RESULTS)} checks passed")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
