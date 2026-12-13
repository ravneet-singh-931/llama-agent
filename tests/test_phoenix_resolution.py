"""Phoenix tracing must not be registered against a host that cannot exist.

A live deployment showed the failure mode. `PHOENIX_ENDPOINT` defaults to
`http://phoenix:6006/v1/traces`, which is the Compose service name. On a PaaS
that name never resolves - and the old code registered the tracer anyway,
because `register_phoenix()` only builds an exporter and succeeds regardless.
The result was three WARN/ERROR lines every few seconds for as long as the
process lived:

    WARNI [opentelemetry.exporter...] Transient error
    HTTPConnectionPool(host='phoenix', port=6006): ... Failed to resolve 'phoenix'

It buried the request log, and the `except Exception` around the call never
fired, because nothing raised.

Registering against an unresolvable host is strictly worse than not registering:
the spans cannot be exported either way, one version just floods the log. The
guard is a DNS lookup, which is cheap, happens once at startup, and fails fast.
"""
import socket
from urllib.parse import urlparse

import pytest


def _resolves(endpoint: str) -> bool:
    """Mirror of the guard in api.py's lifespan."""
    host = urlparse(endpoint).hostname
    if not host:
        return True
    try:
        socket.getaddrinfo(host, None)
        return True
    except OSError:
        return False


def test_unresolvable_compose_host_is_skipped():
    """The exact endpoint from the failing deploy."""
    assert not _resolves("http://phoenix:6006/v1/traces")


def test_unresolvable_host_raises_oserror_not_something_else():
    """The guard catches OSError specifically - pin the exception type.

    If getaddrinfo ever raised something else, the guard in api.py would let it
    escape and take the lifespan with it. Better to find that here.
    """
    with pytest.raises(OSError):
        socket.getaddrinfo("phoenix", None)


def test_localhost_resolves():
    """A reachable collector is still registered - the guard is not a blanket off."""
    assert _resolves("http://localhost:6006/v1/traces")


def test_endpoint_without_host_is_treated_as_resolvable():
    """A malformed endpoint is not this guard's business.

    `register_phoenix` raises its own error for a bad endpoint, and the existing
    `except Exception` around it reports that. Swallowing it here would hide a
    real misconfiguration behind a "cannot resolve None" message.
    """
    assert _resolves("not-a-url")
