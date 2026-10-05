import json
from pathlib import Path
from unittest.mock import patch

import pytest

import production_smoke


def health_payload():
    return {
        "status": "ok",
        "database": "available",
        "integrations": {
            "mongodb": {"configured": True, "available": True},
            "openai": {"configured": True},
            "stripe": {"ready": True},
            "rpiprint": {"ready": True},
            "resend": {"ready": True},
        },
    }


class Response:
    status = 200

    def __init__(self, body=b"", status=200):
        self.body = body
        self.status = status

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def read(self, limit):
        return self.body[:limit]


def test_smoke_checks_accept_healthy_frontend_and_backend(capsys):
    with patch.object(production_smoke, "urlopen", side_effect=[
        Response(b"<html></html>"),
        Response(json.dumps(health_payload()).encode()),
    ]) as open_url:
        production_smoke.run_smoke_checks(
            "https://stories.example",
            "https://api.example",
            sleep=lambda _: None,
        )

    assert open_url.call_count == 2
    assert "OK frontend: https://stories.example" in capsys.readouterr().out


@pytest.mark.parametrize("health", [
    {**health_payload(), "status": "degraded"},
    {**health_payload(), "database": "unavailable"},
    {
        **health_payload(),
        "integrations": {**health_payload()["integrations"], "stripe": {"ready": False}},
    },
])
def test_health_check_fails_for_degraded_database_or_unready_integration(health):
    with patch.object(production_smoke, "_get", return_value=health):
        with pytest.raises(production_smoke.SmokeCheckError, match="degraded or configuration is incomplete"):
            production_smoke._check_health("https://api.example/api/health")


@pytest.mark.parametrize("integration,field", production_smoke.REQUIRED_INTEGRATIONS)
def test_health_check_requires_each_integration_flag(integration, field):
    health = health_payload()
    health["integrations"][integration][field] = False
    with patch.object(production_smoke, "_get", return_value=health):
        with pytest.raises(production_smoke.SmokeCheckError, match=f"{integration}.{field} is not ready"):
            production_smoke._check_health("https://api.example/api/health")


def test_health_check_does_not_log_response_payload_or_secrets(capsys):
    sensitive = "private-health-payload"
    with patch.object(production_smoke, "_get", return_value={
        **health_payload(),
        "status": sensitive,
    }):
        with pytest.raises(production_smoke.SmokeCheckError):
            production_smoke._retry(
                "backend health",
                "https://api.example/api/health?token=must-not-log",
                production_smoke._check_health,
                attempts=1,
            )

    output = capsys.readouterr()
    assert sensitive not in output.out + output.err
    assert "must-not-log" not in output.out + output.err


def test_smoke_check_retries_transient_network_errors_without_logging_query_strings(capsys):
    with patch.object(production_smoke, "urlopen", side_effect=[
        production_smoke.URLError("transient"),
        Response(b"<html></html>"),
        Response(json.dumps(health_payload()).encode()),
    ]) as open_url:
        production_smoke.run_smoke_checks(
            "https://stories.example",
            "https://api.example",
            sleep=lambda _: None,
        )

    assert open_url.call_count == 3
    assert "token" not in capsys.readouterr().out


@pytest.mark.parametrize("url", [
    "",
    "http://stories.example",
    "******stories.example",
    "https://stories.example/?token=secret",
    "https://stories.example/path",
])
def test_site_origins_reject_nonproduction_or_secret_bearing_urls(url):
    with pytest.raises(production_smoke.SmokeCheckError):
        production_smoke._site_origin(url, "PRODUCTION_FRONTEND_URL")


def test_render_and_actions_monitoring_use_the_bounded_smoke_check():
    repository = Path(__file__).resolve().parents[2]
    render_config = (repository / "render.yaml").read_text()
    workflow = (repository / ".github/workflows/production-smoke.yml").read_text()

    assert "healthCheckPath: /api/live" in render_config
    assert "cron: \"*/15 * * * *\"" in workflow
    assert "python backend/production_smoke.py" in workflow
    assert "vars.PRODUCTION_FRONTEND_URL" in workflow
    assert "vars.PRODUCTION_BACKEND_URL" in workflow
    assert "timeout-minutes: 3" in workflow
    assert "group: production-smoke" in workflow
    assert "cancel-in-progress: false" in workflow
