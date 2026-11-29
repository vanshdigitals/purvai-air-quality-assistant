"""Shared slowapi rate limiter and proxy-aware client IP key function (A11, A12)."""

from fastapi import Request
from slowapi import Limiter


def _client_host(request: Request) -> str:
    """Return direct peer host from request.client, or 'unknown' when absent."""
    if request.client is not None and request.client.host:
        return request.client.host
    return "unknown"


def get_rate_limit_key(request: Request) -> str:
    """Return client IP from right-most trusted X-Forwarded-For hop or direct peer.

    The right-most entry (index ``-trusted_proxy_hops``) is added by Render's
    trusted reverse proxy, whereas left-most entries are client-controlled and
    trivially spoofable.
    """
    settings = getattr(request.app.state, "settings", None)
    if settings is not None and getattr(settings, "trust_proxy_headers", False):
        hops = max(1, int(getattr(settings, "trusted_proxy_hops", 1)))
        xff = request.headers.get("x-forwarded-for")
        if xff:
            parts = [part.strip() for part in xff.split(",") if part.strip()]
            if len(parts) >= hops:
                return parts[-hops]
    return _client_host(request)


limiter = Limiter(key_func=get_rate_limit_key)
