"""Local SQLite clipboard history store.

Design goals:
- fast inserts with de-duplication (unique hash),
- fast full-text search through FTS5 when available (LIKE fallback otherwise),
- lazy paged reads so the UI never loads the whole history,
- safe recovery from a corrupted database file.
"""

from __future__ import annotations

import hashlib
import os
import shutil
import sqlite3
import threading
import time
from pathlib import Path

from core.models import ClipboardItem

_SCHEMA = """
CREATE TABLE IF NOT EXISTS items (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    kind TEXT NOT NULL,
    content TEXT NOT NULL,
    hash TEXT NOT NULL UNIQUE,
    image_path TEXT,
    size INTEGER NOT NULL DEFAULT 0,
    pinned INTEGER NOT NULL DEFAULT 0,
    created_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_items_created ON items(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_kind ON items(kind, created_at DESC);
CREATE INDEX IF NOT EXISTS idx_items_pinned ON items(pinned, created_at DESC);
"""

_FTS_SCHEMA = """
CREATE VIRTUAL TABLE IF NOT EXISTS items_fts USING fts5(
    content, content='items', content_rowid='id', tokenize='unicode61'
);
CREATE TRIGGER IF NOT EXISTS items_fts_ai AFTER INSERT ON items BEGIN
    INSERT INTO items_fts(rowid, content) VALUES (new.id, new.content);
END;
CREATE TRIGGER IF NOT EXISTS items_fts_ad AFTER DELETE ON items BEGIN
    INSERT INTO items_fts(items_fts, rowid, content) VALUES ('delete', old.id, old.content);
END;
"""

_COLUMNS = "id, kind, content, image_path, size, pinned, created_at"


def item_hash(kind: str, payload: str) -> str:
    return hashlib.sha256(f"{kind}\0{payload}".encode("utf-8", "surrogatepass")).hexdigest()


class Database:
    """Thread-safe SQLite wrapper for clipboard items."""

    def __init__(self, path: Path | str) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._fts = False
        self._conn = self._open()

    # ------------------------------------------------------------ lifecycle
    def _open(self) -> sqlite3.Connection:
        try:
            return self._connect_and_check()
        except sqlite3.DatabaseError:
            self._quarantine()
            return self._connect_and_check()

    def _connect_and_check(self) -> sqlite3.Connection:
        conn = sqlite3.connect(str(self.path), check_same_thread=False, timeout=5.0)
        conn.row_factory = sqlite3.Row
        try:
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=NORMAL")
            conn.execute("PRAGMA temp_store=MEMORY")
            conn.execute("PRAGMA cache_size=-4000")  # ~4 MB page cache
            check = conn.execute("PRAGMA quick_check").fetchone()
            if check is None or str(check[0]).lower() != "ok":
                conn.close()
                raise sqlite3.DatabaseError("integrity check failed")
            conn.executescript(_SCHEMA)
            self._fts = self._setup_fts(conn)
            conn.commit()
        except sqlite3.DatabaseError:
            try:
                conn.close()
            except sqlite3.Error:
                pass
            raise
        return conn

    def _setup_fts(self, conn: sqlite3.Connection) -> bool:
        try:
            existing = conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name='items_fts'"
            ).fetchone()
            conn.executescript(_FTS_SCHEMA)
            if not existing:
                conn.execute("INSERT INTO items_fts(items_fts) VALUES ('rebuild')")
            return True
        except sqlite3.Error:
            return False

    def _quarantine(self) -> None:
        """Move a corrupted database aside so the app can start clean."""
        stamp = time.strftime("%Y%m%d-%H%M%S")
        for suffix in ("", "-wal", "-shm"):
            side = Path(f"{self.path}{suffix}")
            if side.exists():
                try:
                    side.replace(Path(f"{self.path}.corrupt-{stamp}{suffix}"))
                except OSError:
                    try:
                        side.unlink()
                    except OSError:
                        pass

    def close(self) -> None:
        with self._lock:
            try:
                self._conn.commit()
                self._conn.close()
            except sqlite3.Error:
                pass

    @property
    def uses_fts(self) -> bool:
        return self._fts

    # --------------------------------------------------------------- writes
    def add_item(
        self,
        kind: str,
        content: str,
        image_path: str | None = None,
        size: int = 0,
        created_at: float | None = None,
    ) -> tuple[ClipboardItem, bool]:
        """Insert an item, or move an existing duplicate to the top.

        Returns ``(item, is_new)``.
        """
        payload = image_path if kind == "image" and image_path else content
        digest = item_hash(kind, payload)
        now = time.time() if created_at is None else created_at
        with self._lock:
            row = self._conn.execute(
                f"SELECT {_COLUMNS} FROM items WHERE hash = ?", (digest,)
            ).fetchone()
            if row is not None:
                self._conn.execute("UPDATE items SET created_at = ? WHERE id = ?", (now, row["id"]))
                self._conn.commit()
                item = _row_to_item(row)
                item.created_at = now
                return item, False
            try:
                cur = self._conn.execute(
                    "INSERT INTO items (kind, content, hash, image_path, size, pinned, created_at)"
                    " VALUES (?, ?, ?, ?, ?, 0, ?)",
                    (kind, content, digest, image_path, size, now),
                )
                self._conn.commit()
                item_id = int(cur.lastrowid)
            except sqlite3.Error:
                self._conn.rollback()
                raise
        return ClipboardItem(item_id, kind, content, image_path, size, False, now), True

    def set_pinned(self, item_id: int, pinned: bool) -> None:
        with self._lock:
            self._conn.execute(
                "UPDATE items SET pinned = ? WHERE id = ?", (1 if pinned else 0, item_id)
            )
            self._conn.commit()

    def delete(self, item_id: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM items WHERE id = ?", (item_id,))
            self._conn.commit()

    def clear_all(self, keep_pinned: bool = False) -> int:
        with self._lock:
            if keep_pinned:
                cur = self._conn.execute("DELETE FROM items WHERE pinned = 0")
            else:
                cur = self._conn.execute("DELETE FROM items")
            self._conn.commit()
            return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0

    def trim(self, max_items: int) -> int:
        """Remove the oldest unpinned items above ``max_items`` total items."""
        if max_items <= 0:
            return 0
        with self._lock:
            total = self._conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
            excess = int(total) - max_items
            if excess <= 0:
                return 0
            cur = self._conn.execute(
                "DELETE FROM items WHERE id IN ("
                " SELECT id FROM items WHERE pinned = 0"
                " ORDER BY created_at ASC, id ASC LIMIT ?)",
                (excess,),
            )
            self._conn.commit()
            return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0

    def purge_older_than(self, days: int) -> int:
        """Delete unpinned items older than ``days`` days (0 = no-op)."""
        if days <= 0:
            return 0
        cutoff = time.time() - days * 86400
        with self._lock:
            cur = self._conn.execute(
                "DELETE FROM items WHERE pinned = 0 AND created_at < ?", (cutoff,)
            )
            self._conn.commit()
            return cur.rowcount if cur.rowcount and cur.rowcount > 0 else 0

    # ---------------------------------------------------------------- reads
    def count(self, kind: str | None = None) -> int:
        with self._lock:
            if kind:
                row = self._conn.execute(
                    "SELECT COUNT(*) FROM items WHERE kind = ?", (kind,)
                ).fetchone()
            else:
                row = self._conn.execute("SELECT COUNT(*) FROM items").fetchone()
            return int(row[0]) if row else 0

    def get(self, item_id: int) -> ClipboardItem | None:
        with self._lock:
            row = self._conn.execute(
                f"SELECT {_COLUMNS} FROM items WHERE id = ?", (item_id,)
            ).fetchone()
        return _row_to_item(row) if row is not None else None

    def list_items(
        self, kind: str | None = None, limit: int = 40, offset: int = 0
    ) -> list[ClipboardItem]:
        with self._lock:
            if kind:
                rows = self._conn.execute(
                    f"SELECT {_COLUMNS} FROM items WHERE kind = ?"
                    " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (kind, limit, offset),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    f"SELECT {_COLUMNS} FROM items"
                    " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (limit, offset),
                ).fetchall()
        return [_row_to_item(row) for row in rows]

    def search(
        self, query: str, kind: str | None = None, limit: int = 40, offset: int = 0
    ) -> list[ClipboardItem]:
        query = query.strip()
        if not query:
            return self.list_items(kind=kind, limit=limit, offset=offset)
        with self._lock:
            if self._fts:
                match = _fts_query(query)
                if match:
                    params: list[object] = [match]
                    where = " WHERE items_fts MATCH ?"
                    if kind:
                        where += " AND i.kind = ?"
                        params.append(kind)
                    params.extend([limit, offset])
                    try:
                        rows = self._conn.execute(
                            "SELECT i.id, i.kind, i.content, i.image_path, i.size, i.pinned,"
                            " i.created_at FROM items_fts JOIN items i ON i.id = items_fts.rowid"
                            f"{where} ORDER BY i.pinned DESC, i.created_at DESC, i.id DESC"
                            " LIMIT ? OFFSET ?",
                            params,
                        ).fetchall()
                        if rows or offset > 0:
                            return [_row_to_item(row) for row in rows]
                    except sqlite3.Error:
                        pass  # fall through to LIKE
            # Substring fallback: catches matches inside words (for example "clip" in "LiderClip").
            like = f"%{_escape_like(query)}%"
            if kind:
                rows = self._conn.execute(
                    f"SELECT {_COLUMNS} FROM items WHERE kind = ? AND content LIKE ? ESCAPE '\\'"
                    " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (kind, like, limit, offset),
                ).fetchall()
            else:
                rows = self._conn.execute(
                    f"SELECT {_COLUMNS} FROM items WHERE content LIKE ? ESCAPE '\\'"
                    " ORDER BY pinned DESC, created_at DESC, id DESC LIMIT ? OFFSET ?",
                    (like, limit, offset),
                ).fetchall()
        return [_row_to_item(row) for row in rows]

    def count_results(self, query: str, kind: str | None = None) -> int:
        """Number of matches for a search (used to show result counts)."""
        query = query.strip()
        if not query:
            return self.count(kind)
        with self._lock:
            if self._fts:
                match = _fts_query(query)
                if match:
                    params: list[object] = [match]
                    where = " WHERE items_fts MATCH ?"
                    if kind:
                        where += " AND i.kind = ?"
                        params.append(kind)
                    try:
                        row = self._conn.execute(
                            "SELECT COUNT(*) FROM items_fts JOIN items i ON i.id = items_fts.rowid"
                            + where,
                            params,
                        ).fetchone()
                        count = int(row[0]) if row else 0
                        if count:
                            return count
                    except sqlite3.Error:
                        pass
            like = f"%{_escape_like(query)}%"
            if kind:
                row = self._conn.execute(
                    "SELECT COUNT(*) FROM items WHERE kind = ? AND content LIKE ? ESCAPE '\\'",
                    (kind, like),
                ).fetchone()
            else:
                row = self._conn.execute(
                    "SELECT COUNT(*) FROM items WHERE content LIKE ? ESCAPE '\\'", (like,)
                ).fetchone()
        return int(row[0]) if row else 0

    def image_paths(self) -> set[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT image_path FROM items WHERE image_path IS NOT NULL"
            ).fetchall()
        return {str(r[0]) for r in rows}

    def distinct_kinds(self) -> list[str]:
        with self._lock:
            rows = self._conn.execute("SELECT DISTINCT kind FROM items").fetchall()
        return [str(r[0]) for r in rows]

    def db_size_bytes(self) -> int:
        try:
            return os.path.getsize(self.path)
        except OSError:
            return 0

    def backup_to(self, destination: Path | str) -> None:
        """Write a consistent copy of the database (used by tests/tools)."""
        destination = Path(destination)
        with self._lock:
            target = sqlite3.connect(str(destination))
            try:
                self._conn.backup(target)
            finally:
                target.close()


def _escape_like(value: str) -> str:
    return value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")


def _fts_query(query: str) -> str:
    """Build a safe FTS5 MATCH expression with prefix search for each token."""
    tokens = [t.strip('"') for t in query.replace('"', " ").split() if t.strip('"')]
    if not tokens:
        return ""
    parts = []
    for token in tokens[:8]:
        escaped = token.replace('"', '""')
        parts.append(f'"{escaped}"*')
    return " ".join(parts)


def _row_to_item(row: sqlite3.Row) -> ClipboardItem:
    image_path = row["image_path"]
    if image_path and not os.path.exists(image_path):
        image_path = None
    return ClipboardItem(
        id=int(row["id"]),
        kind=str(row["kind"]),
        content=row["content"] or "",
        image_path=image_path,
        size=int(row["size"] or 0),
        pinned=bool(row["pinned"]),
        created_at=float(row["created_at"]),
    )
