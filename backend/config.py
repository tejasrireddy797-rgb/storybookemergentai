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
    # Fall back to the known frontends plus the current backend's own public URL so the
    # preview/origin the app is actually served from is always accepted (e.g. the Emergent
    # preview domain), without ever allowing the unsafe wildcard.
    fallback = set(DEFAULT_FRONTEND_ORIGINS)
    backend = (os.environ.get("REACT_APP_BACKEND_URL") or "").strip().rstrip("/")
    if backend:
        fallback.add(backend)
    return cleaned or fallback

