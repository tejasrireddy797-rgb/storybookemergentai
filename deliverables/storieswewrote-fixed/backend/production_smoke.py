"""Bounded, read-only production availability and integration-configuration checks."""
import json
import os
import sys
import time
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import Request, urlopen

TIMEOUT_SECONDS = 8
MAX_RESPONSE_BYTES = 65536
MAX_ATTEMPTS = 3
RETRY_DELAY_SECONDS = 2
REQUIRED_INTEGRATIONS = (
    ("mongodb", "configured"),
    ("mongodb", "available"),
    ("openai", "configured"),
    ("stripe", "ready"),
    ("rpiprint", "ready"),
    ("resend", "ready"),
)


class SmokeCheckError(RuntimeError):
    pass


def _site_origin(value, name):
    if not isinstance(value, str) or not value.strip():
        raise SmokeCheckError(f"Set the {name} repository variable to the public HTTPS service origin.")
    parsed = urlsplit(value.strip())
    if (
        parsed.scheme != "https"
        or not parsed.netloc
        or parsed.username
        or parsed.password
        or parsed.path not in ("", "/")
        or parsed.query
        or parsed.fragment
    ):
        raise SmokeCheckError(f"{name} must be a public HTTPS origin without credentials, path, query, or fragment.")
    return f"{parsed.scheme}://{parsed.netloc}"


def _safe_url(url):
    parsed = urlsplit(url)
    return f"{parsed.scheme}://{parsed.netloc}{parsed.path}"


def _get(url, *, expect_json):
    request = Request(url, headers={"User-Agent": "Stories-We-Wrote-production-smoke/1.0"})
    try:
        with urlopen(request, timeout=TIMEOUT_SECONDS) as response:
            status = response.status
            body = response.read(MAX_RESPONSE_BYTES + 1)
    except HTTPError as error:
        raise SmokeCheckError(f"HTTP {error.code} from {_safe_url(url)}") from None
    except (URLError, TimeoutError, OSError) as error:
        reason = getattr(error, "reason", None)
        kind = type(reason or error).__name__
        raise SmokeCheckError(f"Request failed for {_safe_url(url)} ({kind})") from None

    if status != 200:
        raise SmokeCheckError(f"HTTP {status} from {_safe_url(url)}")
    if len(body) > MAX_RESPONSE_BYTES:
        raise SmokeCheckError(f"Response too large from {_safe_url(url)}")
    if expect_json:
        try:
            return json.loads(body)
        except (UnicodeDecodeError, json.JSONDecodeError):
            raise SmokeCheckError(f"Invalid JSON from {_safe_url(url)}") from None
    return None


def _retry(label, url, check, *, attempts=MAX_ATTEMPTS, delay=RETRY_DELAY_SECONDS, sleep=time.sleep):
    last_error = None
    for attempt in range(1, attempts + 1):
        try:
            check(url)
            print(f"OK {label}: {_safe_url(url)}")
            return
        except SmokeCheckError as error:
            last_error = error
            if attempt < attempts:
                sleep(delay)
    raise SmokeCheckError(f"{label} failed after {attempts} attempts: {last_error}")


def _check_health(url):
    payload = _get(url, expect_json=True)
    issues = []
    if not isinstance(payload, dict):
        raise SmokeCheckError("Health response must be a JSON object.")
    if payload.get("status") != "ok":
        issues.append("status is not ok")
    if payload.get("database") != "available":
        issues.append("database is unavailable")
    integrations = payload.get("integrations")
    if not isinstance(integrations, dict):
        issues.append("integration status is missing")
    else:
        for integration, field in REQUIRED_INTEGRATIONS:
            data = integrations.get(integration)
            if not isinstance(data, dict) or data.get(field) is not True:
                issues.append(f"{integration}.{field} is not ready")
    if issues:
        raise SmokeCheckError("Health is degraded or configuration is incomplete: " + ", ".join(issues))


def run_smoke_checks(frontend_url, backend_url, *, attempts=MAX_ATTEMPTS, delay=RETRY_DELAY_SECONDS, sleep=time.sleep):
    frontend = _site_origin(frontend_url, "PRODUCTION_FRONTEND_URL")
    backend = _site_origin(backend_url, "PRODUCTION_BACKEND_URL")
    _retry("frontend", frontend, lambda url: _get(url, expect_json=False), attempts=attempts, delay=delay, sleep=sleep)
    _retry("backend health", f"{backend}/api/health", _check_health, attempts=attempts, delay=delay, sleep=sleep)


def main():
    try:
        run_smoke_checks(
            os.environ.get("PRODUCTION_FRONTEND_URL"),
            os.environ.get("PRODUCTION_BACKEND_URL"),
        )
    except SmokeCheckError as error:
        print(f"Production smoke check failed: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
