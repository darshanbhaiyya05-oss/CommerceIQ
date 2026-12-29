"""Reusable, secure PostgreSQL connection management using Psycopg 3.

Security principles:
- Zero hardcoded passwords.
- Never prints or logs password values or full DSN secrets.
- Supports non-sensitive env vars (DB_HOST, DB_PORT, DB_NAME, DB_USER, DB_CONNECT_TIMEOUT).
- Supports optional local `.env` (gitignored), libpq pgpass.conf / PGPASSWORD,
  or secure interactive `getpass` prompt (once per ETL execution).
"""

from __future__ import annotations

import getpass
import os
import sys
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Iterator

import psycopg

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
DOTENV_PATH = PROJECT_ROOT / ".env"

# Deterministic advisory-lock ID preventing simultaneous incompatible CommerceIQ ETL loads
ETL_ADVISORY_LOCK_ID = 72491005


@dataclass(frozen=True)
class DBConfig:
    host: str = "127.0.0.1"
    port: int = 5432
    dbname: str = "commerceiq"
    user: str = "postgres"
    connect_timeout: int = 10

    def safe_summary(self) -> str:
        """Return non-sensitive connection description safe for logs."""
        return f"postgresql://{self.user}@{self.host}:{self.port}/{self.dbname} (timeout={self.connect_timeout}s)"


def _load_dotenv_non_sensitive(path: Path = DOTENV_PATH) -> None:
    """Load simple KEY=VALUE lines from local `.env` without overriding existing env vars."""
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


def load_db_config(load_dotenv: bool = True) -> DBConfig:
    if load_dotenv:
        _load_dotenv_non_sensitive()
    return DBConfig(
        host=os.environ.get("DB_HOST", os.environ.get("PGHOST", "127.0.0.1")),
        port=int(os.environ.get("DB_PORT", os.environ.get("PGPORT", "5432"))),
        dbname=os.environ.get("DB_NAME", os.environ.get("PGDATABASE", "commerceiq")),
        user=os.environ.get("DB_USER", os.environ.get("PGUSER", "postgres")),
        connect_timeout=int(os.environ.get("DB_CONNECT_TIMEOUT", "10")),
    )


def _has_external_pg_auth() -> bool:
    """Check whether libpq/env credentials appear configured (without reading values)."""
    if os.environ.get("DB_PASSWORD") or os.environ.get("PGPASSWORD"):
        return True
    appdata = os.environ.get("APPDATA", "")
    if appdata and (Path(appdata) / "postgresql" / "pgpass.conf").exists():
        return True
    pgpass_unix = Path.home() / ".pgpass"
    return pgpass_unix.exists()


def resolve_password(config: DBConfig, allow_prompt: bool = True) -> str | None:
    """Resolve DB password securely without exposing it in logs or chat.

    Returns explicit password string or None (letting libpq use pgpass.conf/PGPASSWORD).
    """
    env_pw = os.environ.get("DB_PASSWORD")
    if env_pw:
        return env_pw
    if _has_external_pg_auth():
        return None
    if not allow_prompt:
        return None
    if not sys.stdin.isatty():
        raise RuntimeError(
            "No PostgreSQL password configured and stdin is not interactive. "
            "Run this command directly in your local PowerShell terminal to enter the password securely, "
            "or configure local pgpass.conf / DB_PASSWORD."
        )
    return getpass.getpass(f"PostgreSQL password for {config.user}@{config.host}:{config.port}/{config.dbname}: ")


@contextmanager
def connect_postgres(
    config: DBConfig | None = None,
    password: str | None = None,
    autocommit: bool = False,
) -> Iterator[psycopg.Connection]:
    """Context-managed Psycopg 3 connection with timeout and automatic cleanup."""
    cfg = config or load_db_config()
    kwargs = {
        "host": cfg.host,
        "port": cfg.port,
        "dbname": cfg.dbname,
        "user": cfg.user,
        "connect_timeout": cfg.connect_timeout,
        "autocommit": autocommit,
    }
    if password is not None:
        kwargs["password"] = password

    conn = psycopg.connect(**kwargs)
    try:
        yield conn
    finally:
        if not conn.closed:
            conn.close()


def acquire_advisory_lock(conn: psycopg.Connection, lock_id: int = ETL_ADVISORY_LOCK_ID) -> None:
    """Acquire non-blocking session-level advisory lock to guard against concurrent ETL loads."""
    with conn.cursor() as cur:
        cur.execute("SELECT pg_try_advisory_lock(%s);", (lock_id,))
        locked = cur.fetchone()[0]
    if not locked:
        raise RuntimeError(
            f"Another CommerceIQ ETL process holds advisory lock {lock_id}. Aborting to prevent concurrent load."
        )


def release_advisory_lock(conn: psycopg.Connection, lock_id: int = ETL_ADVISORY_LOCK_ID) -> None:
    """Safely release advisory lock if connection is still open."""
    if conn.closed:
        return
    try:
        with conn.cursor() as cur:
            cur.execute("SELECT pg_advisory_unlock(%s);", (lock_id,))
    except Exception:
        # Connection may be in aborted transaction state; PostgreSQL releases session locks on close.
        pass
