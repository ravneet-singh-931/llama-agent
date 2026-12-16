"""Helpers for adapting application database URLs to synchronous drivers.

The application connects to PostgreSQL with asyncpg, whose URL accepts
``ssl=require``. psycopg2 (used by Alembic and the startup health check) names
the same libpq option ``sslmode=require``. Keep the async application URL
untouched and use these functions only on copies for synchronous connections.
"""

from urllib.parse import unquote_plus, urlsplit, urlunsplit


_POSTGRES_SCHEMES = frozenset({
    "postgres",
    "postgresql",
    "postgresql+asyncpg",
    "postgresql+psycopg",
    "postgresql+psycopg2",
})

_SQLALCHEMY_SYNC_SCHEMES = {
    "postgresql+asyncpg": "postgresql+psycopg2",
    "postgresql+psycopg": "postgresql+psycopg2",
    "sqlite+aiosqlite": "sqlite",
}

_PSYCOPG2_SCHEMES = {
    "postgres": "postgresql",
    "postgresql+asyncpg": "postgresql",
    "postgresql+psycopg": "postgresql",
    "postgresql+psycopg2": "postgresql",
}


def _psycopg2_query(query: str) -> str:
    """Translate asyncpg's ``ssl`` query option to libpq's ``sslmode``.

    An explicitly supplied ``sslmode`` wins if both forms are present; in that
    case the unsupported ``ssl`` option is dropped instead of being passed to
    psycopg2 as an invalid connection option. Unrelated query parameters and
    their original encoding/order are preserved exactly.
    """
    parameters = query.split("&")

    def _name(parameter: str) -> str:
        return unquote_plus(parameter.partition("=")[0])

    if not any(_name(parameter) == "ssl" for parameter in parameters):
        return query

    has_sslmode = any(_name(parameter) == "sslmode" for parameter in parameters)
    translated = []
    for parameter in parameters:
        key, separator, value = parameter.partition("=")
        if unquote_plus(key) == "ssl":
            if not has_sslmode:
                translated.append("sslmode" + separator + value)
                has_sslmode = True
        else:
            translated.append(parameter)
    return "&".join(translated)


def _adapt_url(url: str, schemes: dict[str, str]) -> str:
    parts = urlsplit(url)

    # urlunsplit collapses the three slashes in SQLite URLs with an empty
    # authority (sqlite:///path), so for this scheme change only the prefix.
    if parts.scheme == "sqlite+aiosqlite":
        return "sqlite" + url[len(parts.scheme):]

    scheme = schemes.get(parts.scheme, parts.scheme)
    query = (
        _psycopg2_query(parts.query)
        if parts.scheme in _POSTGRES_SCHEMES
        else parts.query
    )
    if scheme == parts.scheme and query == parts.query:
        return url
    return urlunsplit((scheme, parts.netloc, parts.path, query, parts.fragment))


def to_sync_sqlalchemy_url(url: str) -> str:
    """Return a psycopg2/SQLite SQLAlchemy URL for synchronous work.

    This is for Alembic and similar synchronous SQLAlchemy consumers only. Do
    not replace the URL passed to ``create_async_engine`` with this result.
    """
    return _adapt_url(url, _SQLALCHEMY_SYNC_SCHEMES)


def to_psycopg2_url(url: str) -> str:
    """Return a plain PostgreSQL URL suitable for ``psycopg2.connect``."""
    return _adapt_url(url, _PSYCOPG2_SCHEMES)
