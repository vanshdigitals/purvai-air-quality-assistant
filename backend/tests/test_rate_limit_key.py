"""Tests for spoof-resistant X-Forwarded-For rate-limit key extraction (P0-2)."""

from types import SimpleNamespace

from app.api.rate_limit import get_rate_limit_key
from starlette.requests import Request


def _make_request(
    *,
    xff: str | None = None,
    client_host: str | None = "10.0.0.5",
    trust_proxy_headers: bool = True,
    trusted_proxy_hops: int = 1,
) -> Request:
    """Build a minimal Starlette Request with configured proxy settings."""
    headers: list[tuple[bytes, bytes]] = []
    if xff is not None:
        headers.append((b"x-forwarded-for", xff.encode("ascii")))
    scope: dict[str, object] = {
        "type": "http",
        "method": "GET",
        "path": "/api/v1/chat",
        "headers": headers,
        "client": (client_host, 12345) if client_host is not None else None,
        "app": SimpleNamespace(
            state=SimpleNamespace(
                settings=SimpleNamespace(
                    trust_proxy_headers=trust_proxy_headers,
                    trusted_proxy_hops=trusted_proxy_hops,
                )
            )
        ),
    }
    return Request(scope)


def test_spoofed_first_hop_with_same_last_hop_shares_key() -> None:
    """Different client-supplied left hops with identical right-most hop share one bucket."""
    req1 = _make_request(xff="1.1.1.1, 203.0.113.10")
    req2 = _make_request(xff="9.9.9.9, 8.8.8.8, 203.0.113.10")
    assert get_rate_limit_key(req1) == "203.0.113.10"
    assert get_rate_limit_key(req1) == get_rate_limit_key(req2)


def test_different_last_hops_get_different_keys() -> None:
    """Requests appended with distinct proxy-observed right-most IPs get distinct keys."""
    req1 = _make_request(xff="1.1.1.1, 203.0.113.10")
    req2 = _make_request(xff="1.1.1.1, 203.0.113.11")
    assert get_rate_limit_key(req1) != get_rate_limit_key(req2)


def test_missing_or_short_header_falls_back_to_client_host_or_unknown() -> None:
    """Missing/short X-Forwarded-For falls back to request.client.host, then 'unknown'."""
    assert get_rate_limit_key(_make_request(xff=None, client_host="198.51.100.2")) == "198.51.100.2"
    assert get_rate_limit_key(_make_request(xff="203.0.113.10", trusted_proxy_hops=2)) == "10.0.0.5"
    assert get_rate_limit_key(_make_request(xff=None, client_host=None)) == "unknown"


def test_trust_proxy_headers_false_ignores_xff() -> None:
    """When TRUST_PROXY_HEADERS is false, X-Forwarded-For is ignored completely."""
    req = _make_request(
        xff="1.1.1.1, 203.0.113.10",
        client_host="192.0.2.4",
        trust_proxy_headers=False,
    )
    assert get_rate_limit_key(req) == "192.0.2.4"


def test_trusted_proxy_hops_two_picks_second_from_right() -> None:
    """trusted_proxy_hops=2 selects the second right-most IP from X-Forwarded-For."""
    req = _make_request(
        xff="198.51.100.9, 203.0.113.42, 10.20.30.40",
        trusted_proxy_hops=2,
    )
    assert get_rate_limit_key(req) == "203.0.113.42"
