"""Remote Chroma must use TLS/auth and never silently degrade to local storage."""
import sys
import types
from unittest.mock import Mock

import pytest

import modules.vector_store as vector_store


def _fake_chromadb(monkeypatch, *, client=None):
    module = types.ModuleType("chromadb")
    module.HttpClient = Mock(return_value=client or types.SimpleNamespace(heartbeat=Mock()))
    monkeypatch.setitem(sys.modules, "chromadb", module)
    return module


def _clear_chroma_env(monkeypatch):
    for name in (
        "CHROMA_SERVER_URL",
        "CHROMA_SERVER_TOKEN",
        "CHROMA_SERVER_TOKEN_FILE",
    ):
        monkeypatch.delenv(name, raising=False)


def _patch_store(monkeypatch):
    store = object()
    factory = Mock(return_value=store)
    monkeypatch.setattr(vector_store, "VectorStore", factory)
    return store, factory


def test_railway_https_uses_tls_and_bearer_token(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    monkeypatch.setenv("CHROMA_SERVER_URL", "https://my-chroma.up.railway.app")
    monkeypatch.setenv("CHROMA_SERVER_TOKEN", "test-token-not-real")
    client = types.SimpleNamespace(heartbeat=Mock())
    chromadb = _fake_chromadb(monkeypatch, client=client)
    store, store_factory = _patch_store(monkeypatch)

    result = vector_store.get_vector_store(str(tmp_path))

    assert result is store
    chromadb.HttpClient.assert_called_once_with(
        host="my-chroma.up.railway.app",
        port=443,
        ssl=True,
        headers={"Authorization": "Bearer test-token-not-real"},
    )
    client.heartbeat.assert_called_once_with()
    store_factory.assert_called_once_with(str(tmp_path), client=client)


def test_public_https_chroma_requires_a_token(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    monkeypatch.setenv("CHROMA_SERVER_URL", "https://my-chroma.up.railway.app")
    chromadb = _fake_chromadb(monkeypatch)
    store_factory = Mock()
    monkeypatch.setattr(vector_store, "VectorStore", store_factory)

    with pytest.raises(ValueError, match="CHROMA_SERVER_TOKEN is required"):
        vector_store.get_vector_store(str(tmp_path))

    chromadb.HttpClient.assert_not_called()
    store_factory.assert_not_called()


def test_remote_connection_failure_does_not_fall_back_locally(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    monkeypatch.setenv("CHROMA_SERVER_URL", "https://my-chroma.up.railway.app")
    monkeypatch.setenv("CHROMA_SERVER_TOKEN", "test-token-not-real")
    chromadb = _fake_chromadb(
        monkeypatch,
        client=types.SimpleNamespace(
            heartbeat=Mock(side_effect=ConnectionError("test connection failure"))
        ),
    )
    store_factory = Mock()
    monkeypatch.setattr(vector_store, "VectorStore", store_factory)

    with pytest.raises(RuntimeError, match="refusing to fall back to local storage"):
        vector_store.get_vector_store(str(tmp_path))

    chromadb.HttpClient.assert_called_once()
    store_factory.assert_not_called()


def test_token_without_server_url_is_a_configuration_error(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    monkeypatch.setenv("CHROMA_SERVER_TOKEN", "test-token-not-real")
    chromadb = _fake_chromadb(monkeypatch)

    with pytest.raises(ValueError, match="requires CHROMA_SERVER_URL"):
        vector_store.get_vector_store(str(tmp_path))

    chromadb.HttpClient.assert_not_called()


def test_local_compose_url_keeps_http_default_and_works_without_auth(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    monkeypatch.setenv("CHROMA_SERVER_URL", "http://chromadb:8000")
    client = types.SimpleNamespace(heartbeat=Mock())
    chromadb = _fake_chromadb(monkeypatch, client=client)
    store, store_factory = _patch_store(monkeypatch)

    result = vector_store.get_vector_store(str(tmp_path))

    assert result is store
    chromadb.HttpClient.assert_called_once_with(
        host="chromadb", port=8000, ssl=False, headers=None
    )
    client.heartbeat.assert_called_once_with()
    store_factory.assert_called_once_with(str(tmp_path), client=client)


def test_no_remote_url_keeps_local_development_fallback(monkeypatch, tmp_path):
    _clear_chroma_env(monkeypatch)
    _fake_chromadb(monkeypatch)
    store, store_factory = _patch_store(monkeypatch)

    assert vector_store.get_vector_store(str(tmp_path)) is store
    store_factory.assert_called_once_with(str(tmp_path))
