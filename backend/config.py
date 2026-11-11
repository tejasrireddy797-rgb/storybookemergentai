import os

DEFAULT_FRONTEND_ORIGINS = {
    "https://www.storieswewrote.com",
    "https://storieswewrote.com",
    "http://localhost:3000",
    "http://127.0.0.1:3000",
}


def configured_frontend_origins() -> set[str]:
    raw = [os.environ.get("FRONTEND_URL", ""), *os.environ.get("CORS_ORIGINS", "").split(",")]
    cleaned = {o.strip().rstrip("/") for o in raw if o and o.strip() and o.strip() != "*"}
    return cleaned or set(DEFAULT_FRONTEND_ORIGINS)

