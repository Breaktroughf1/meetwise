"""Set the exact API, Supabase (and optional Sentry) hosts in the web app's CSP (M1 #24).

    python3 scripts/set_web_hosts.py --api https://meetwise-api.onrender.com \
        --supabase https://abcd1234.supabase.co [--sentry https://o123.ingest.de.sentry.io]

Vercel's config cannot read environment variables, so the hosts are written into
frontend/vercel.json; commit the result. Wildcards such as *.onrender.com are not accepted: they
would let a script send data to anyone else's app on the same platform.
"""

import argparse
import json
import re
import sys
from pathlib import Path

VERCEL_JSON = Path(__file__).resolve().parent.parent / "frontend" / "vercel.json"
ORIGIN = re.compile(r"^https://[a-z0-9]([a-z0-9-]*[a-z0-9])?(\.[a-z0-9]([a-z0-9-]*[a-z0-9])?)+$")


def origin(value: str) -> str:
    value = value.strip().rstrip("/").lower()
    if not ORIGIN.match(value):
        raise argparse.ArgumentTypeError(f"expected https://host with no path or wildcard: {value!r}")
    return value


def set_connect_src(csp: str, origins: list[str]) -> str:
    directives = [d.strip() for d in csp.split(";") if d.strip()]
    out = []
    for d in directives:
        out.append("connect-src " + " ".join(["'self'", *origins]) if d.startswith("connect-src") else d)
    return "; ".join(out)


def update(config: dict, origins: list[str]) -> int:
    changed = 0
    for rule in config.get("headers", []):
        for header in rule.get("headers", []):
            if header.get("key") == "Content-Security-Policy" and "connect-src" in header["value"]:
                header["value"] = set_connect_src(header["value"], origins)
                changed += 1
    return changed


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--api", type=origin, required=True)
    ap.add_argument("--supabase", type=origin, required=True)
    ap.add_argument("--sentry", type=origin)
    ap.add_argument("--file", type=Path, default=VERCEL_JSON)
    args = ap.parse_args(argv)
    origins = [args.api, args.supabase] + ([args.sentry] if args.sentry else [])
    config = json.loads(args.file.read_text())
    if update(config, origins) == 0:
        print("No CSP with connect-src found in", args.file, file=sys.stderr)
        return 1
    args.file.write_text(json.dumps(config, indent=2) + "\n")
    print("connect-src 'self' " + " ".join(origins))
    return 0


if __name__ == "__main__":
    sys.exit(main())
