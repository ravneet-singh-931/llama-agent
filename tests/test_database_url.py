"""Sync database URLs must translate asyncpg's SSL option for psycopg2."""

from modules.database_url import to_psycopg2_url, to_sync_sqlalchemy_url


def test_alembic_url_converts_neon_ssl_option_without_changing_other_parameters():
    async_url = (
        "postgresql+asyncpg://agent:p%40ss@ep-neon.example/db"
        "?ssl=require&application_name=llama-agent"
    )

    assert to_sync_sqlalchemy_url(async_url) == (
        "postgresql+psycopg2://agent:p%40ss@ep-neon.example/db"
        "?sslmode=require&application_name=llama-agent"
    )
    # The helper returns a derived URL; it never mutates the application's URL.
    assert "ssl=require" in async_url
    assert "sslmode" not in async_url


def test_health_check_url_uses_plain_psycopg2_scheme_and_sslmode():
    async_url = "postgresql+asyncpg://agent:secret@neon.example/db?ssl=require"

    assert to_psycopg2_url(async_url) == (
        "postgresql://agent:secret@neon.example/db?sslmode=require"
    )


def test_explicit_sslmode_takes_precedence_over_asyncpg_ssl():
    url = "postgresql+asyncpg://agent@neon.example/db?ssl=require&sslmode=verify-full"

    assert to_sync_sqlalchemy_url(url) == (
        "postgresql+psycopg2://agent@neon.example/db?sslmode=verify-full"
    )


def test_rewrite_preserves_original_encoding_of_other_query_values():
    url = (
        "postgresql+asyncpg://agent@neon.example/db"
        "?ssl=require&application_name=my+app&options=-c%20search_path%3Dpublic"
    )

    assert to_sync_sqlalchemy_url(url) == (
        "postgresql+psycopg2://agent@neon.example/db"
        "?sslmode=require&application_name=my+app&options=-c%20search_path%3Dpublic"
    )


def test_ssl_query_translation_is_idempotent_and_preserves_other_options():
    url = (
        "postgresql+psycopg2://agent@neon.example/db"
        "?application_name=my+app&sslmode=require"
    )

    assert to_sync_sqlalchemy_url(url) == url


def test_sqlite_async_driver_still_converts_for_migrations():
    url = "sqlite+aiosqlite:///tmp/test.db"

    assert to_sync_sqlalchemy_url(url) == "sqlite:///tmp/test.db"


def test_already_sync_absolute_sqlite_url_keeps_all_path_slashes():
    url = "sqlite:////tmp/test.db"

    assert to_sync_sqlalchemy_url(url) == url
