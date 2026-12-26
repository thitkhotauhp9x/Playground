"""Process-safe Oxford HTML cache backed by SQLite Write-Ahead Logging."""

from __future__ import annotations

import argparse
import logging
import os
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Callable

LOGGER = logging.getLogger(__name__)
SCHEMA_VERSION = 1
DEFAULT_CACHE_PATH = Path("data/cache/oxford_cache.db")
SUCCESS_TTL = 30 * 24 * 60 * 60
NOT_FOUND_TTL = 24 * 60 * 60


@dataclass(frozen=True, slots=True)
class CacheEntry:
    body: str
    status_code: int
    final_url: str | None
    encoding: str | None
    fetched_at: float
    expires_at: float


class CacheMetrics:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._values = dict.fromkeys(
            ("cache_hits", "cache_misses", "cache_writes", "cache_errors"), 0
        )

    def increment(self, name: str) -> None:
        with self._lock:
            self._values[name] += 1

    def snapshot(self) -> dict[str, int]:
        with self._lock:
            return dict(self._values)


def _env_bool(name: str, default: bool) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().casefold() not in {
        "", "0", "false", "no", "off"
    }


def _env_int(name: str, default: int) -> int:
    value = os.getenv(name)
    if value is None:
        return default
    try:
        parsed = int(value)
    except ValueError as error:
        raise ValueError(f"{name} must be an integer") from error
    if parsed < 0:
        raise ValueError(f"{name} must not be negative")
    return parsed


class OxfordPageCache:
    """Each operation owns a connection; WAL readers coexist and SQLite serializes writes."""

    def __init__(
        self,
        path: str | Path | None = None,
        *,
        enabled: bool | None = None,
        success_ttl_seconds: int | None = None,
        not_found_ttl_seconds: int | None = None,
        busy_timeout_ms: int | None = None,
        busy_retries: int = 3,
        clock: Callable[[], float] = time.time,
    ) -> None:
        self.path = Path(path or os.getenv("OXFORD_CACHE_PATH", DEFAULT_CACHE_PATH))
        self.enabled = (
            _env_bool("OXFORD_CACHE_ENABLED", True) if enabled is None else enabled
        )
        self.success_ttl = (
            _env_int("OXFORD_CACHE_TTL_SECONDS", SUCCESS_TTL)
            if success_ttl_seconds is None else success_ttl_seconds
        )
        self.not_found_ttl = (
            _env_int("OXFORD_CACHE_NEGATIVE_TTL_SECONDS", NOT_FOUND_TTL)
            if not_found_ttl_seconds is None else not_found_ttl_seconds
        )
        self.busy_timeout_ms = (
            _env_int("OXFORD_CACHE_BUSY_TIMEOUT_MS", 30_000)
            if busy_timeout_ms is None else busy_timeout_ms
        )
        if min(self.success_ttl, self.not_found_ttl, self.busy_timeout_ms, busy_retries) < 0:
            raise ValueError("TTL, busy timeout, and retry values must not be negative")
        self.busy_retries = busy_retries
        self._clock = clock
        self._init_lock = threading.Lock()
        self._initialized = False
        self._available = self.enabled
        self.metrics = CacheMetrics()

    @staticmethod
    def cache_key(word: str) -> str:
        normalized = " ".join(word.split()).casefold()
        return f"oxford:en:br:{normalized}"

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(
            self.path, timeout=self.busy_timeout_ms / 1000
        )
        connection.execute(f"PRAGMA busy_timeout={self.busy_timeout_ms}")
        connection.execute("PRAGMA synchronous=NORMAL")
        return connection

    def _initialize_once(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = self._connect()
        try:
            connection.execute("PRAGMA journal_mode=WAL")
            version = connection.execute("PRAGMA user_version").fetchone()[0]
            if version not in (0, SCHEMA_VERSION):
                raise sqlite3.DatabaseError(f"Unsupported cache schema version: {version}")
            connection.execute(
                """
                CREATE TABLE IF NOT EXISTS dictionary_cache (
                    cache_key TEXT PRIMARY KEY,
                    body TEXT NOT NULL,
                    status_code INTEGER NOT NULL CHECK (status_code IN (200, 404)),
                    final_url TEXT,
                    encoding TEXT,
                    fetched_at REAL NOT NULL,
                    expires_at REAL NOT NULL,
                    schema_version INTEGER NOT NULL
                )
                """
            )
            connection.execute(f"PRAGMA user_version={SCHEMA_VERSION}")
            connection.commit()
        finally:
            connection.close()

    def _quarantine(self) -> None:
        suffix = f".corrupt-{int(self._clock() * 1000)}"
        for path in (self.path, Path(f"{self.path}-wal"), Path(f"{self.path}-shm")):
            if path.exists():
                path.replace(Path(f"{path}{suffix}"))

    def _ensure_initialized(self) -> bool:
        if not self.enabled or not self._available:
            return False
        if self._initialized:
            return True
        with self._init_lock:
            if self._initialized:
                return True
            try:
                for attempt in range(self.busy_retries + 1):
                    try:
                        self._initialize_once()
                        break
                    except sqlite3.OperationalError as error:
                        busy = any(
                            token in str(error).casefold()
                            for token in ("locked", "busy")
                        )
                        if not busy or attempt >= self.busy_retries:
                            raise
                        time.sleep(min(0.05 * (2**attempt), 1.0))
            except sqlite3.DatabaseError as error:
                message = str(error).casefold()
                if any(token in message for token in ("malformed", "not a database", "schema version")):
                    try:
                        self._quarantine()
                        self._initialize_once()
                    except (OSError, sqlite3.Error):
                        LOGGER.exception("Unable to recover Oxford cache")
                        self._available = False
                        self.metrics.increment("cache_errors")
                        return False
                else:
                    LOGGER.warning("Oxford cache initialization failed: %s", error)
                    self._available = False
                    self.metrics.increment("cache_errors")
                    return False
            except (OSError, sqlite3.Error):
                LOGGER.exception("Oxford cache initialization failed")
                self._available = False
                self.metrics.increment("cache_errors")
                return False
            self._initialized = True
        return True

    def _run(self, operation: Callable[[sqlite3.Connection], object]) -> object | None:
        if not self._ensure_initialized():
            return None
        for attempt in range(self.busy_retries + 1):
            connection = None
            try:
                connection = self._connect()
                with connection:
                    return operation(connection)
            except sqlite3.OperationalError as error:
                if not any(token in str(error).casefold() for token in ("locked", "busy")):
                    LOGGER.warning("Oxford cache operation failed: %s", error)
                    self.metrics.increment("cache_errors")
                    return None
                if attempt >= self.busy_retries:
                    LOGGER.warning("Oxford cache remained busy after retries: %s", error)
                    self.metrics.increment("cache_errors")
                    return None
                time.sleep(min(0.05 * (2**attempt), 1.0))
            except sqlite3.Error:
                LOGGER.exception("Oxford cache operation failed")
                self.metrics.increment("cache_errors")
                return None
            finally:
                if connection is not None:
                    connection.close()
        return None

    def get(self, word: str) -> CacheEntry | None:
        now = self._clock()
        key = self.cache_key(word)

        def read(connection: sqlite3.Connection) -> CacheEntry | None:
            row = connection.execute(
                """SELECT body, status_code, final_url, encoding, fetched_at, expires_at
                   FROM dictionary_cache WHERE cache_key=? AND schema_version=?""",
                (key, SCHEMA_VERSION),
            ).fetchone()
            if row is None:
                return None
            if row[5] <= now:
                connection.execute("DELETE FROM dictionary_cache WHERE cache_key=?", (key,))
                return None
            return CacheEntry(*row)

        entry = self._run(read)
        if isinstance(entry, CacheEntry):
            self.metrics.increment("cache_hits")
            return entry
        self.metrics.increment("cache_misses")
        return None

    def put(
        self, word: str, *, body: str, status_code: int,
        final_url: str | None, encoding: str | None
    ) -> bool:
        if not self.enabled or status_code not in (200, 404):
            return False
        ttl = self.success_ttl if status_code == 200 else self.not_found_ttl
        if ttl <= 0:
            return False
        fetched_at = self._clock()
        values = (
            self.cache_key(word), body, status_code, final_url, encoding,
            fetched_at, fetched_at + ttl, SCHEMA_VERSION
        )

        def write(connection: sqlite3.Connection) -> bool:
            connection.execute(
                """
                INSERT INTO dictionary_cache
                    (cache_key, body, status_code, final_url, encoding,
                     fetched_at, expires_at, schema_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(cache_key) DO UPDATE SET
                    body=excluded.body, status_code=excluded.status_code,
                    final_url=excluded.final_url, encoding=excluded.encoding,
                    fetched_at=excluded.fetched_at, expires_at=excluded.expires_at,
                    schema_version=excluded.schema_version
                """,
                values,
            )
            return True

        succeeded = self._run(write) is True
        if succeeded:
            self.metrics.increment("cache_writes")
        return succeeded

    def clear(self) -> bool:
        return self._run(
            lambda connection: connection.execute("DELETE FROM dictionary_cache").rowcount >= 0
        ) is True

    def checkpoint(self) -> bool:
        return self._run(
            lambda connection: connection.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone() is not None
        ) is True

    def backup_to(self, destination: str | Path) -> bool:
        if not self._ensure_initialized() or not self.path.exists():
            return False
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.resolve() == self.path.resolve():
            raise ValueError("Snapshot destination must differ from the live database")
        source_connection = target_connection = None
        try:
            source_connection = self._connect()
            target_connection = sqlite3.connect(target, timeout=30)
            source_connection.backup(target_connection)
            return True
        except (OSError, sqlite3.Error):
            LOGGER.exception("Unable to create Oxford cache snapshot")
            self.metrics.increment("cache_errors")
            return False
        finally:
            if target_connection is not None:
                target_connection.close()
            if source_connection is not None:
                source_connection.close()


def restore_snapshot(snapshot: str | Path, database: str | Path) -> bool:
    source_path, target_path = Path(snapshot), Path(database)
    if not source_path.is_file():
        LOGGER.info("No Oxford cache snapshot found; starting empty")
        return False
    if source_path.resolve() == target_path.resolve():
        raise ValueError("Snapshot and live database paths must differ")
    target_path.parent.mkdir(parents=True, exist_ok=True)
    source_connection = target_connection = None
    try:
        source_connection = sqlite3.connect(source_path, timeout=30)
        target_connection = sqlite3.connect(target_path, timeout=30)
        source_connection.backup(target_connection)
        target_connection.execute("PRAGMA journal_mode=WAL")
        target_connection.commit()
        return True
    except (OSError, sqlite3.Error):
        LOGGER.exception("Unable to restore Oxford cache snapshot; starting empty")
        return False
    finally:
        if target_connection is not None:
            target_connection.close()
        if source_connection is not None:
            source_connection.close()


_CACHE: OxfordPageCache | None = None
_CACHE_LOCK = threading.Lock()


def get_oxford_cache() -> OxfordPageCache:
    global _CACHE
    if _CACHE is None:
        with _CACHE_LOCK:
            if _CACHE is None:
                _CACHE = OxfordPageCache()
    return _CACHE


def finalize_oxford_cache() -> dict[str, int]:
    cache = get_oxford_cache()
    cache.checkpoint()
    snapshot_path = os.getenv("OXFORD_CACHE_SNAPSHOT_PATH")
    if snapshot_path:
        cache.backup_to(snapshot_path)
    return cache.metrics.snapshot()


def _main() -> None:
    parser = argparse.ArgumentParser(description="Manage the Oxford SQLite cache.")
    commands = parser.add_subparsers(dest="command", required=True)
    restore = commands.add_parser("restore", help="Restore a CI cache snapshot.")
    restore.add_argument("--snapshot", required=True)
    restore.add_argument("--database", required=True)
    clear = commands.add_parser("clear", help="Clear all cached Oxford responses.")
    clear.add_argument(
        "--database",
        default=os.getenv("OXFORD_CACHE_PATH", str(DEFAULT_CACHE_PATH)),
    )
    args = parser.parse_args()
    if args.command == "restore":
        if restore_snapshot(args.snapshot, args.database):
            print("Oxford cache snapshot restored.")
        else:
            print("No usable Oxford cache snapshot; starting with an empty cache.")
    elif args.command == "clear":
        if OxfordPageCache(args.database).clear():
            print("Oxford cache cleared.")
        else:
            raise SystemExit("Unable to clear Oxford cache.")


if __name__ == "__main__":
    _main()
