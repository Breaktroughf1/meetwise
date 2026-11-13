"""M1 #24: deploy helpers in the repository's scripts/ folder."""

import importlib.util
import json
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[3]


def load(name: str):
    spec = importlib.util.spec_from_file_location(name, ROOT / "scripts" / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    spec.loader.exec_module(module)
    return module


set_web_hosts = load("set_web_hosts")


def csp_of(path: Path) -> list[str]:
    config = json.loads(path.read_text())
    return [
        h["value"]
        for rule in config["headers"]
        for h in rule["headers"]
        if h["key"] == "Content-Security-Policy"
    ]


def test_committed_vercel_config_has_no_wildcard_hosts() -> None:
    (csp,) = [v for v in csp_of(ROOT / "frontend" / "vercel.json") if "connect-src" in v]
    connect = next(d for d in csp.split(";") if d.strip().startswith("connect-src"))
    assert "*" not in connect  # placeholders until scripts/set_web_hosts.py is run
    assert "require-trusted-types-for 'script'" in csp and "frame-ancestors 'none'" in csp


def test_sets_exact_hosts_and_keeps_the_other_directives(tmp_path: Path) -> None:
    target = tmp_path / "vercel.json"
    shutil.copy(ROOT / "frontend" / "vercel.json", target)
    before = csp_of(target)
    code = set_web_hosts.main(
        [
            "--file",
            str(target),
            "--api",
            "https://Meetwise-API.onrender.com/",
            "--supabase",
            "https://abcd1234.supabase.co",
        ]
    )
    assert code == 0
    (after,) = [v for v in csp_of(target) if "connect-src" in v]
    assert (
        "connect-src 'self' https://meetwise-api.onrender.com https://abcd1234.supabase.co" in after
    )
    assert after.replace(after[after.index("connect-src") :].split(";")[0], "") == before[
        0
    ].replace(before[0][before[0].index("connect-src") :].split(";")[0], "")


@pytest.mark.parametrize(
    "bad",
    [
        "https://*.onrender.com",
        "http://api.example.com",
        "https://api.example.com/path",
        "api.example.com",
    ],
)
def test_refuses_wildcards_http_and_paths(tmp_path: Path, bad: str) -> None:
    target = tmp_path / "vercel.json"
    shutil.copy(ROOT / "frontend" / "vercel.json", target)
    with pytest.raises(SystemExit):
        set_web_hosts.main(
            ["--file", str(target), "--api", bad, "--supabase", "https://a.supabase.co"]
        )


def test_render_blueprint_uses_the_docker_image_and_staging() -> None:
    import yaml

    blueprint = yaml.safe_load((ROOT / "render.yaml").read_text())
    (api,) = blueprint["services"]
    env = {e["key"]: e.get("value") for e in api["envVars"]}
    assert api["runtime"] == "docker" and api["dockerfilePath"] == "./backend/Dockerfile"
    assert env["APP_ENV"] == "staging" and env["GEMINI_TIER"] == "free"  # PLAN-01 Q2 until M7
    assert env["LLM_MODEL"] == "gemini-3.5-flash" and env["PORT"] == "8000"
    secrets = {e["key"] for e in api["envVars"] if e.get("sync") is False}
    assert {"DATABASE_URL", "GEMINI_API_KEY", "SUPABASE_SERVICE_ROLE_KEY"} <= secrets
    assert all("value" not in e for e in api["envVars"] if e["key"] in secrets)
