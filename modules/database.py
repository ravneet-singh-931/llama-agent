"""
Database Module - PostgreSQL Integration
Replaces JSON file storage with proper database

Tables:
- users: User accounts and authentication
- conversations: Chat history
- facts: Key-value fact storage
- documents: Uploaded document metadata
- api_keys: API key management
"""

import os
import asyncio
import uuid
from datetime import datetime
from typing import Optional, Dict
from contextlib import asynccontextmanager

# SQLAlchemy for database ORM
from sqlalchemy import (
    String,
    Text,
    DateTime,
    Boolean,
    Integer,
    ForeignKey,
    JSON,
    Index,
)
from sqlalchemy.ext.asyncio import (
    create_async_engine,
    AsyncSession,
    async_sessionmaker,
)
from sqlalchemy.orm import (
    DeclarativeBase,
    Mapped,
    mapped_column,
    relationship,
)
from sqlalchemy.dialects.postgresql import UUID

from modules.database_url import to_sync_sqlalchemy_url

# For password hashing (bcrypt directly — passlib incompatible with bcrypt 5.x)
import bcrypt as _bcrypt


# ============ BASE MODEL ============


class Base(DeclarativeBase):
    """Base class for all database models"""


# ============ USER MODEL ============


class User(Base):
    """User account model"""
    __tablename__ = "users"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    username: Mapped[str] = mapped_column(String(50), unique=True, nullable=False, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    hashed_password: Mapped[str] = mapped_column(String(255), nullable=False)
    full_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    is_admin: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    api_keys = relationship("ApiKey", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")

    def verify_password(self, password: str) -> bool:
        """Verify password against hash (False, never raises; see verify_password)."""
        return verify_password(password, self.hashed_password)

    @staticmethod
    def hash_password(password: str) -> str:
        """Hash a password"""
        salt = _bcrypt.gensalt()
        return _bcrypt.hashpw(password.encode("utf-8"), salt).decode("utf-8")


# ============ API KEY MODEL ============


class ApiKey(Base):
    """API key model for programmatic access"""
    __tablename__ = "api_keys"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    last_used: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Rate limiting
    requests_per_minute: Mapped[int] = mapped_column(Integer, default=60)
    requests_today: Mapped[int] = mapped_column(Integer, default=0)

    # Relationship
    user = relationship("User", back_populates="api_keys")


# ============ CONVERSATION MODEL ============


class Conversation(Base):
    """Conversation/chat history model"""
    __tablename__ = "conversations"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    title: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    # Relationships
    user = relationship("User", back_populates="conversations")
    messages = relationship("Message", back_populates="conversation", cascade="all, delete-orphan")

    # Index for faster queries
    __table_args__ = (
        Index("idx_conversation_user", "user_id"),
        Index("idx_conversation_created", "created_at"),
    )


# ============ MESSAGE MODEL ============


class Message(Base):
    """Individual message in a conversation"""
    __tablename__ = "messages"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    conversation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("conversations.id"), nullable=False
    )
    role: Mapped[str] = mapped_column(String(20), nullable=False)  # "user", "assistant", "system"
    content: Mapped[str] = mapped_column(Text, nullable=False)
    metadata_json: Mapped[Optional[Dict]] = mapped_column(JSON, nullable=True)  # Tools used, response time, etc.
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Relationship
    conversation = relationship("Conversation", back_populates="messages")

    # Indexes for faster queries
    __table_args__ = (
        Index("idx_message_conversation", "conversation_id"),
        Index("idx_message_created", "created_at"),
    )


# ============ FACT MODEL ============


class Fact(Base):
    """Key-value fact storage"""
    __tablename__ = "facts"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    key: Mapped[str] = mapped_column(String(255), nullable=False)
    value: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Composite unique constraint - one fact per key per user
    __table_args__ = (
        Index("idx_fact_user_key", "user_id", "key", unique=True),
    )


# ============ DOCUMENT MODEL ============


class Document(Base):
    """Uploaded document metadata"""
    __tablename__ = "documents"

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id"), nullable=False)
    filename: Mapped[str] = mapped_column(String(255), nullable=False)
    file_path: Mapped[str] = mapped_column(String(500), nullable=False)
    file_size: Mapped[int] = mapped_column(Integer, nullable=False)
    content_type: Mapped[str] = mapped_column(String(100), nullable=False)
    chunk_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)

    # Index for user's documents
    __table_args__ = (
        Index("idx_document_user", "user_id"),
    )


# Keep outbound connection attempts bounded during startup. The asyncpg and
# aiosqlite dialects both accept a ``timeout`` connect argument; Alembic's
# psycopg2 engine uses the corresponding ``connect_timeout`` option below.
DB_CONNECT_TIMEOUT_SECONDS = 5


# ============ DATABASE MANAGER ============


class DatabaseManager:
    """
    Async database manager using SQLAlchemy
    
    Usage:
        db = DatabaseManager()
        async with db.session() as session:
            # Use session for database operations
            result = await session.execute(select(User))
    """

    def __init__(self, database_url: Optional[str] = None):
        """
        Initialize database manager
        
        Args:
            database_url: PostgreSQL connection URL
                         Format: postgresql+asyncpg://user:pass@host:port/dbname
                         If not provided, reads from DATABASE_URL env var
        """
        if database_url is None:
            from modules.secrets import resolve_database_url
            database_url = resolve_database_url()

        self.database_url = database_url
        self.engine = create_async_engine(
            database_url,
            echo=os.getenv("DB_ECHO", "false").lower() == "true",  # SQL logging
            pool_size=20,
            max_overflow=10,
            pool_pre_ping=True,  # Auto-reconnect on connection loss
            connect_args={"timeout": DB_CONNECT_TIMEOUT_SECONDS},
        )
        self.session_factory = async_sessionmaker(
            self.engine,
            class_=AsyncSession,
            expire_on_commit=False,
        )

    @asynccontextmanager
    async def session(self):
        """Get a database session"""
        async with self.session_factory() as session:
            try:
                yield session
                await session.commit()
            except Exception:
                await session.rollback()
                raise
            finally:
                await session.close()

    async def init_db(self):
        """Ensure the schema is present — dev-friendly, upgrade-aware.

        This used to be `Base.metadata.create_all` and nothing else, which has a
        trap that is invisible until it costs you a deployment: **create_all
        creates missing tables and never alters an existing one**. Verified — add
        a column to a model, run create_all against a database that already has
        the table, and the column is silently not created:

            v1 columns: ['id', 'name']
            v2 columns: ['id', 'name']        <- the new field never arrived

        A release that adds a field to `users` would start cleanly, print
        "✅ Database initialized", and then fail every query that reads that
        field — at request time, in production.

        So the order is now:

        1. If the database has no `alembic_version` table but DOES have our
           tables, it predates migrations. **Stamp it at the baseline** rather
           than re-creating it, so an existing deployment is adopted, not
           clobbered.
        2. Apply migrations to `head`.
        3. If Alembic is unavailable for any reason, fall back to `create_all`
           and say so loudly. Starting is more important than being tidy, and a
           dev box without the migration tooling should still run.

        Returns a short string describing what happened, for the startup log and
        for tests to assert on.
        """
        try:
            from alembic import command
            from alembic.config import Config
            from sqlalchemy import inspect
            import pathlib

            root = pathlib.Path(__file__).resolve().parent.parent
            cfg = Config(str(root / "alembic.ini"))

            def _has_table(conn, name: str) -> bool:
                return inspect(conn).has_table(name)

            async with self.engine.begin() as conn:
                already_has_schema = await conn.run_sync(_has_table, "users")
                has_version = await conn.run_sync(_has_table, "alembic_version")

            def _run(sync_conn_url: str) -> str:
                # env.py resolves the URL itself (one source of truth), so the
                # target has to be handed over the way env.py reads it — setting
                # `sqlalchemy.url` in the Config is ignored and would silently
                # point migrations at whatever the environment says instead.
                #
                # This is a process-global mutation, so it is always undone: a
                # leaked ALEMBIC_DATABASE_URL makes a LATER test migrate the
                # wrong database, which shows up as an unrelated failure in
                # another file. (It did exactly that the first time.)
                previous = os.environ.get("ALEMBIC_DATABASE_URL")
                os.environ["ALEMBIC_DATABASE_URL"] = sync_conn_url
                try:
                    if already_has_schema and not has_version:
                        # Adopt a pre-migrations database; do not re-create it.
                        command.stamp(cfg, "head")
                        adopted = True
                    else:
                        command.upgrade(cfg, "head")
                        adopted = False
                finally:
                    if previous is None:
                        os.environ.pop("ALEMBIC_DATABASE_URL", None)
                    else:
                        os.environ["ALEMBIC_DATABASE_URL"] = previous
                return "adopted" if adopted else "migrated"

            result = await asyncio.to_thread(
                _run, to_sync_sqlalchemy_url(self.database_url)
            )
            print(f"✅ Database schema ready ({result})")
            return result
        except Exception as e:
            # Do not refuse to start because migrations could not run: a dev
            # box without alembic, or a read-only database, should still boot.
            async with self.engine.begin() as conn:
                await conn.run_sync(Base.metadata.create_all)
            print(f"⚠️  Migrations unavailable ({e}); used create_all instead. "
                  f"New COLUMNS will NOT be added to an existing database.")
            return "create_all"

    async def close(self):
        """Close database connections"""
        await self.engine.dispose()


# ============ HELPER FUNCTIONS ============


def generate_api_key() -> str:
    """Generate a secure API key"""
    return f"sk-{uuid.uuid4().hex}"


# bcrypt hashes at most 72 BYTES and raises ValueError beyond that -- it does
# not truncate silently. The old code passed the password straight in, so any
# password over 72 bytes crashed: /auth/register returned a generic 500, and
# login raised ValueError ("Invalid salt"-adjacent) instead of rejecting the
# attempt. 73 ASCII characters, or 19 emoji, was enough.
#
# The fix is to reject at the edge with a usable message, not to truncate.
# Truncating would make "correct horse battery staple..." and its first 72
# bytes the same password, which is a silent weakening in exchange for
# turning a crash into a wrong answer.
BCRYPT_MAX_BYTES = 72


def password_bytes(password: str) -> bytes:
    """Encode a password to UTF-8, rejecting anything bcrypt cannot hash.

    Raises ValueError with a message a caller can show a user.
    """
    raw = (password or "").encode("utf-8")
    if len(raw) > BCRYPT_MAX_BYTES:
        raise ValueError(
            f"Password is too long: {len(raw)} bytes, maximum is "
            f"{BCRYPT_MAX_BYTES}. Shorten it by "
            f"{len(raw) - BCRYPT_MAX_BYTES} bytes (an accented or emoji "
            "character can be several bytes)."
        )
    return raw


def hash_password(password: str) -> str:
    """Hash a password. Raises ValueError if it exceeds bcrypt's limit."""
    return _bcrypt.hashpw(
        password_bytes(password), _bcrypt.gensalt()
    ).decode("utf-8")


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Verify a password against its hash.

    Returns False -- never raises -- for a password that cannot be valid: too
    long for bcrypt, or a stored hash that is not a bcrypt hash at all (a
    corrupt row, a migrated column). An authentication check that raises is a
    500 on the login path; an authentication check that returns False is a
    rejected login.
    """
    try:
        return _bcrypt.checkpw(
            password_bytes(plain_password),
            hashed_password.encode("utf-8"),
        )
    except (ValueError, TypeError):
        return False


# ============ SINGLETON INSTANCE ============

# Global database manager instance
_db_manager: Optional[DatabaseManager] = None


def get_db_manager() -> DatabaseManager:
    """Get or create the database manager singleton"""
    global _db_manager
    if _db_manager is None:
        _db_manager = DatabaseManager()
    return _db_manager
