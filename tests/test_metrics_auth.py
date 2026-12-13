"""`/metrics` is public unless a token is configured.

It used to answer 200 to anyone. On Compose that was internal-only and fine. On a
public PaaS URL it exposed route names, error counts, the agent task mix and
per-user LLM spend - real operational detail, handed to any scanner that found
the host.

It also broke Grafana Cloud's "Metrics Endpoint" integration, which sends the
credentials you configure and reports

  "Please ensure your URL is correctly setup to handle authentication credentials"

for a target that *ignores* the Authorization header instead of validating it.
That message is not a network error, which is why it survived three deploys of
checking the URL: the URL was always right, and the endpoint was always open.

Two things are pinned here:
  - with no token set, behaviour is exactly as before (200, no auth) - so an
    existing Prometheus or the Compose stack keeps working untouched;
  - with a token set, anonymous and wrong tokens get 401 *with a
    WWW-Authenticate header*, and both Bearer and Basic forms are accepted,
    because a scrape-job form produces Basic from a username/password pair.
"""
import base64
import importlib

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def client(monkeypatch):
    monkeypatch.delenv("METRICS_SCRAPE_TOKEN", raising=False)
    monkeypatch.setenv("METRICS_ALLOW_PROXIED", "1")
    import api

    importlib.reload(api)
    return TestClient(api.app)


def _auth_bearer(token):
    return {"Authorization": f"Bearer {token}"}


def _auth_basic(user, password):
    raw = base64.b64encode(f"{user}:{password}".encode()).decode()
    return {"Authorization": f"Basic {raw}"}


def test_unset_token_keeps_the_endpoint_open(client):
    """Backwards compatibility: no token configured, no auth required."""
    r = client.get("/metrics")
    assert r.status_code == 200
    assert "python_info" in r.text


def test_configured_token_rejects_anonymous(client, monkeypatch):
    monkeypatch.setenv("METRICS_SCRAPE_TOKEN", "s3cret")
    r = client.get("/metrics")
    assert r.status_code == 401
    # Grafana's integration probes for this. Without it the response looks like
    # a generic failure rather than "authenticate please".
    assert "bearer" in r.headers.get("www-authenticate", "").lower()


def test_configured_token_rejects_a_wrong_token(client, monkeypatch):
    monkeypatch.setenv("METRICS_SCRAPE_TOKEN", "s3cret")
    assert client.get("/metrics", headers=_auth_bearer("nope")).status_code == 401


def test_bearer_token_is_accepted(client, monkeypatch):
    """What Prometheus and Alloy send."""
    monkeypatch.setenv("METRICS_SCRAPE_TOKEN", "s3cret")
    r = client.get("/metrics", headers=_auth_bearer("s3cret"))
    assert r.status_code == 200
    assert "python_info" in r.text


def test_basic_auth_carries_the_token_in_the_password(client, monkeypatch):
    """What a Grafana scrape-job form produces from username + password."""
    monkeypatch.setenv("METRICS_SCRAPE_TOKEN", "s3cret")
    assert client.get("/metrics", headers=_auth_basic("grafana", "s3cret")).status_code == 200
    assert client.get("/metrics", headers=_auth_basic("grafana", "wrong")).status_code == 401


def test_malformed_basic_header_is_rejected_not_crashed(client, monkeypatch):
    """A non-base64 Authorization header must not raise out of the handler."""
    monkeypatch.setenv("METRICS_SCRAPE_TOKEN", "s3cret")
    r = client.get("/metrics", headers={"Authorization": "Basic !!!not-base64!!!"})
    assert r.status_code == 401
