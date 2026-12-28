"""Dedicated SQLite application store for users, sessions, conversations, watchlists, memos, and caches."""
from __future__ import annotations

from contextlib import closing
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
import uuid

SCHEMA_VERSION = 3
MEMO_SCHEMA_VERSION = 2

DDL = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS schema_meta (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS users (
    id TEXT PRIMARY KEY,
    email TEXT UNIQUE NOT NULL,
    display_name TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    guest_expires_at TEXT,
    guest_requests INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    csrf_token TEXT NOT NULL,
    created_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    idle_expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    snapshot_fingerprint TEXT NOT NULL,
    dataset_kind TEXT NOT NULL,
    scope_json TEXT NOT NULL DEFAULT '{}',
    filing_scope_json TEXT,
    last_context_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS messages (
    id TEXT PRIMARY KEY,
    conversation_id TEXT NOT NULL REFERENCES conversations(id) ON DELETE CASCADE,
    role TEXT NOT NULL,
    content TEXT NOT NULL,
    resolved_question TEXT,
    scope_json TEXT,
    status TEXT,
    request_id TEXT,
    payload_json TEXT,
    client_turn_id TEXT,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS watchlists (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT '',
    name TEXT NOT NULL,
    tickers_json TEXT NOT NULL,
    years_json TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS query_cache (
    request_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT '',
    snapshot_id TEXT NOT NULL,
    snapshot_fingerprint TEXT NOT NULL,
    dataset_kind TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS screening_cache (
    screening_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT '',
    snapshot_id TEXT NOT NULL,
    snapshot_fingerprint TEXT NOT NULL,
    dataset_kind TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS memos (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL DEFAULT '',
    title TEXT NOT NULL,
    template TEXT NOT NULL,
    snapshot_id TEXT NOT NULL,
    snapshot_fingerprint TEXT NOT NULL,
    dataset_kind TEXT NOT NULL,
    scope_json TEXT NOT NULL,
    notes TEXT NOT NULL DEFAULT '',
    tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    schema_version INTEGER NOT NULL DEFAULT 2
);

CREATE TABLE IF NOT EXISTS memo_items (
    id TEXT PRIMARY KEY,
    memo_id TEXT NOT NULL REFERENCES memos(id) ON DELETE CASCADE,
    item_type TEXT NOT NULL,
    source_request_id TEXT,
    payload_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id);
CREATE INDEX IF NOT EXISTS idx_conversations_user ON conversations(user_id, updated_at);
CREATE INDEX IF NOT EXISTS idx_messages_conv ON messages(conversation_id, created_at);
CREATE UNIQUE INDEX IF NOT EXISTS idx_messages_client_turn ON messages(conversation_id, role, client_turn_id) WHERE client_turn_id IS NOT NULL;
CREATE INDEX IF NOT EXISTS idx_watchlists_user ON watchlists(user_id);
CREATE INDEX IF NOT EXISTS idx_memos_user ON memos(user_id);
CREATE INDEX IF NOT EXISTS idx_query_cache_user ON query_cache(user_id, created_at);
CREATE INDEX IF NOT EXISTS idx_screening_cache_user ON screening_cache(user_id, created_at);
"""


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


class AppStore:
    """Thread-safe owner-isolated SQLite repository kept separate from immutable facts.sqlite."""

    def __init__(self, db_path: str | Path):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    def _connect(self) -> sqlite3.Connection:
        con = sqlite3.connect(self.db_path, timeout=10.0)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys = ON")
        con.execute("PRAGMA busy_timeout = 5000")
        return con

    def _ensure_column(self, con: sqlite3.Connection, table: str, col: str, ddl_type: str) -> None:
        cols = {r["name"] for r in con.execute(f"PRAGMA table_info({table})").fetchall()}
        if col not in cols:
            con.execute(f"ALTER TABLE {table} ADD COLUMN {col} {ddl_type}")

    def init_db(self) -> None:
        with closing(self._connect()) as con:
            # First run column migrations if an older v1 app DB already exists on disk
            existing_tables = {
                r["name"] for r in con.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall()
            }
            for tbl in ("watchlists", "query_cache", "screening_cache", "memos"):
                if tbl in existing_tables:
                    self._ensure_column(con, tbl, "user_id", "TEXT NOT NULL DEFAULT ''")
            if "users" in existing_tables:
                self._ensure_column(con, "users", "guest_expires_at", "TEXT")
                self._ensure_column(con, "users", "guest_requests", "INTEGER NOT NULL DEFAULT 0")
            if "conversations" in existing_tables:
                self._ensure_column(con, "conversations", "last_context_json", "TEXT NOT NULL DEFAULT '{}'")
            con.executescript(DDL)
            con.execute(
                "INSERT OR REPLACE INTO schema_meta (key, value) VALUES ('schema_version', ?)",
                (str(SCHEMA_VERSION),),
            )
            con.commit()

    # ---------------- Users & Sessions ---------------- #

    def create_user(self, email: str, display_name: str, password_hash: str) -> dict:
        uid = uuid.uuid4().hex[:16]
        norm_email = email.strip().lower()
        clean_name = display_name.strip()
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                "INSERT INTO users (id, email, display_name, password_hash, created_at, updated_at) VALUES (?, ?, ?, ?, ?, ?)",
                (uid, norm_email, clean_name, password_hash, now, now),
            )
            con.commit()
        return {
            "id": uid,
            "is_guest": False,
            "email": norm_email,
            "display_name": clean_name,
            "created_at": now,
            "updated_at": now,
        }

    def get_user_by_email(self, email: str) -> dict | None:
        norm = email.strip().lower()
        with closing(self._connect()) as con:
            r = con.execute(
                "SELECT id, email, display_name, password_hash, created_at, updated_at, guest_expires_at FROM users WHERE email = ?",
                (norm,),
            ).fetchone()
        return dict(r) if r else None

    def get_user_by_id(self, user_id: str) -> dict | None:
        with closing(self._connect()) as con:
            r = con.execute(
                "SELECT id, email, display_name, created_at, updated_at, guest_expires_at FROM users WHERE id = ?",
                (user_id,),
            ).fetchone()
        if not r:
            return None
        user = dict(r)
        user["is_guest"] = user.pop("guest_expires_at") is not None
        if user["is_guest"]:
            user["email"] = ""
        return user

    def update_user_display_name(self, user_id: str, display_name: str) -> dict | None:
        now = _utc_now()
        clean_name = display_name.strip()
        with closing(self._connect()) as con:
            cur = con.execute(
                "UPDATE users SET display_name = ?, updated_at = ? WHERE id = ?",
                (clean_name, now, user_id),
            )
            con.commit()
            if cur.rowcount == 0:
                return None
        return self.get_user_by_id(user_id)

    def create_guest(self, token_hash: str, csrf_token: str, expires_at: str, max_guests: int) -> dict | None:
        """Create a temporary owner and its session atomically, with a shared issuance cap.

        Logged-out guest accounts count toward the cap until expiry, preventing
        immediate quota resets through repeated logout/login.
        """
        uid = uuid.uuid4().hex
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute("BEGIN IMMEDIATE")
            count = con.execute(
                "SELECT COUNT(*) FROM users WHERE guest_expires_at > ?", (now,)
            ).fetchone()[0]
            if count >= max_guests:
                con.rollback()
                return None
            con.execute(
                """INSERT INTO users
                   (id, email, display_name, password_hash, created_at, updated_at, guest_expires_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (uid, f"{uid}@guest.invalid", "Guest Analyst", "!guest", now, now, expires_at),
            )
            con.execute(
                """INSERT INTO sessions
                   (token_hash, user_id, csrf_token, created_at, last_seen_at, expires_at, idle_expires_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (token_hash, uid, csrf_token, now, now, expires_at, expires_at),
            )
            con.commit()
        return {"id": uid, "email": "", "display_name": "Guest Analyst",
                "is_guest": True, "created_at": now, "guest_expires_at": expires_at}

    def consume_guest_request(self, user_id: str, limit: int) -> bool:
        """Atomically reserve one write/research action before executing it."""
        now = _utc_now()
        with closing(self._connect()) as con:
            cur = con.execute(
                """UPDATE users SET guest_requests = guest_requests + 1
                   WHERE id = ? AND guest_expires_at > ? AND guest_requests < ?""",
                (user_id, now, limit),
            )
            con.commit()
            return cur.rowcount == 1

    def purge_expired_guests(self, cutoff: str) -> None:
        """Remove only expired guest-owned records, including legacy non-FK tables."""
        with closing(self._connect()) as con:
            con.execute("BEGIN IMMEDIATE")
            owners = "SELECT id FROM users WHERE guest_expires_at <= ?"
            for table in ("watchlists", "query_cache", "screening_cache", "memos"):
                con.execute(f"DELETE FROM {table} WHERE user_id IN ({owners})", (cutoff,))
            con.execute("DELETE FROM users WHERE guest_expires_at <= ?", (cutoff,))
            con.commit()

    def create_session(
        self,
        token_hash: str,
        user_id: str,
        csrf_token: str,
        expires_at: str,
        idle_expires_at: str,
    ) -> dict:
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT INTO sessions (token_hash, user_id, csrf_token, created_at, last_seen_at, expires_at, idle_expires_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (token_hash, user_id, csrf_token, now, now, expires_at, idle_expires_at),
            )
            con.commit()
        return {
            "token_hash": token_hash,
            "user_id": user_id,
            "csrf_token": csrf_token,
            "created_at": now,
            "expires_at": expires_at,
            "idle_expires_at": idle_expires_at,
        }

    def get_session(self, token_hash: str) -> dict | None:
        with closing(self._connect()) as con:
            r = con.execute(
                """
                SELECT s.token_hash, s.user_id, s.csrf_token, s.created_at, s.last_seen_at,
                       s.expires_at, s.idle_expires_at,
                       u.email, u.display_name, u.created_at AS user_created_at, u.guest_expires_at
                FROM sessions s
                JOIN users u ON u.id = s.user_id
                WHERE s.token_hash = ?
                """,
                (token_hash,),
            ).fetchone()
        return dict(r) if r else None

    def touch_session(self, token_hash: str, idle_expires_at: str) -> None:
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                "UPDATE sessions SET last_seen_at = ?, idle_expires_at = ? WHERE token_hash = ?",
                (now, idle_expires_at, token_hash),
            )
            con.commit()

    def delete_session(self, token_hash: str) -> bool:
        with closing(self._connect()) as con:
            cur = con.execute("DELETE FROM sessions WHERE token_hash = ?", (token_hash,))
            con.commit()
            return cur.rowcount > 0

    def delete_user_sessions(self, user_id: str) -> None:
        with closing(self._connect()) as con:
            con.execute("DELETE FROM sessions WHERE user_id = ?", (user_id,))
            con.commit()

    # ---------------- Conversations & Messages ---------------- #

    def _conv_row_to_dict(self, r: sqlite3.Row) -> dict:
        return {
            "id": r["id"],
            "user_id": r["user_id"],
            "title": r["title"],
            "snapshot_id": r["snapshot_id"],
            "snapshot_fingerprint": r["snapshot_fingerprint"],
            "dataset_kind": r["dataset_kind"],
            "scope": json.loads(r["scope_json"] or "{}"),
            "filing_scope": json.loads(r["filing_scope_json"]) if r["filing_scope_json"] else None,
            "last_context": json.loads(r["last_context_json"] or "{}"),
            "created_at": r["created_at"],
            "updated_at": r["updated_at"],
        }

    def list_conversations(self, user_id: str) -> list[dict]:
        with closing(self._connect()) as con:
            rows = con.execute(
                """
                SELECT c.*, COUNT(m.id) AS message_count
                FROM conversations c
                LEFT JOIN messages m ON m.conversation_id = c.id
                WHERE c.user_id = ?
                GROUP BY c.id
                ORDER BY c.updated_at DESC
                """,
                (user_id,),
            ).fetchall()
        out = []
        for r in rows:
            item = self._conv_row_to_dict(r)
            item["message_count"] = r["message_count"]
            out.append(item)
        return out

    def create_conversation(
        self,
        user_id: str,
        title: str,
        snapshot_id: str,
        snapshot_fingerprint: str,
        dataset_kind: str,
        scope: dict,
        filing_scope: dict | None = None,
    ) -> dict:
        cid = uuid.uuid4().hex[:16]
        now = _utc_now()
        init_ctx = {
            "tickers": scope.get("tickers", []),
            "fiscal_years": scope.get("fiscal_years", []),
            "metrics": [],
            "topic": "",
        }
        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT INTO conversations (
                    id, user_id, title, snapshot_id, snapshot_fingerprint, dataset_kind,
                    scope_json, filing_scope_json, last_context_json, created_at, updated_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    cid,
                    user_id,
                    title.strip(),
                    snapshot_id,
                    snapshot_fingerprint,
                    dataset_kind,
                    json.dumps(scope),
                    json.dumps(filing_scope) if filing_scope else None,
                    json.dumps(init_ctx),
                    now,
                    now,
                ),
            )
            con.commit()
        return self.get_conversation(cid, user_id)

    def get_conversation(self, conversation_id: str, user_id: str) -> dict | None:
        with closing(self._connect()) as con:
            c = con.execute(
                "SELECT * FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if not c:
                return None
            msgs = con.execute(
                """
                SELECT id, conversation_id, role, content, resolved_question, scope_json,
                       status, request_id, payload_json, client_turn_id, created_at
                FROM messages
                WHERE conversation_id = ?
                ORDER BY created_at ASC, rowid ASC
                """,
                (conversation_id,),
            ).fetchall()
        conv = self._conv_row_to_dict(c)
        conv["messages"] = [
            {
                "id": m["id"],
                "conversation_id": m["conversation_id"],
                "role": m["role"],
                "content": m["content"],
                "resolved_question": m["resolved_question"],
                "scope": json.loads(m["scope_json"]) if m["scope_json"] else None,
                "status": m["status"],
                "request_id": m["request_id"],
                "payload": json.loads(m["payload_json"]) if m["payload_json"] else None,
                "client_turn_id": m["client_turn_id"],
                "created_at": m["created_at"],
            }
            for m in msgs
        ]
        return conv

    def get_message_pair_by_client_turn(self, conversation_id: str, user_id: str, client_turn_id: str) -> list[dict]:
        with closing(self._connect()) as con:
            c = con.execute(
                "SELECT id FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if not c:
                return []
            rows = con.execute(
                """
                SELECT id, conversation_id, role, content, resolved_question, scope_json,
                       status, request_id, payload_json, client_turn_id, created_at
                FROM messages
                WHERE conversation_id = ? AND client_turn_id = ?
                ORDER BY rowid ASC
                """,
                (conversation_id, client_turn_id),
            ).fetchall()
        return [
            {
                "id": m["id"],
                "conversation_id": m["conversation_id"],
                "role": m["role"],
                "content": m["content"],
                "resolved_question": m["resolved_question"],
                "scope": json.loads(m["scope_json"]) if m["scope_json"] else None,
                "status": m["status"],
                "request_id": m["request_id"],
                "payload": json.loads(m["payload_json"]) if m["payload_json"] else None,
                "client_turn_id": m["client_turn_id"],
                "created_at": m["created_at"],
            }
            for m in rows
        ]

    def append_conversation_turns(
        self,
        conversation_id: str,
        user_id: str,
        user_content: str,
        resolved_question: str | None,
        assistant_content: str,
        scope: dict | None,
        status: str,
        request_id: str | None,
        payload: dict | None,
        new_context: dict | None = None,
        client_turn_id: str | None = None,
        new_title: str | None = None,
    ) -> dict | None:
        now_u = _utc_now()
        now_a = _utc_now()
        uid_msg = uuid.uuid4().hex[:16]
        aid_msg = uuid.uuid4().hex[:16]
        with closing(self._connect()) as con:
            row = con.execute(
                "SELECT id, last_context_json, title FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if not row:
                return None
            con.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, resolved_question, scope_json,
                    status, request_id, payload_json, client_turn_id, created_at
                )
                VALUES (?, ?, 'user', ?, ?, ?, NULL, NULL, NULL, ?, ?)
                """,
                (
                    uid_msg,
                    conversation_id,
                    user_content,
                    resolved_question,
                    json.dumps(scope) if scope else None,
                    client_turn_id,
                    now_u,
                ),
            )
            con.execute(
                """
                INSERT INTO messages (
                    id, conversation_id, role, content, resolved_question, scope_json,
                    status, request_id, payload_json, client_turn_id, created_at
                )
                VALUES (?, ?, 'assistant', ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    aid_msg,
                    conversation_id,
                    assistant_content,
                    resolved_question,
                    json.dumps(scope) if scope else None,
                    status,
                    request_id,
                    json.dumps(payload, ensure_ascii=False) if payload else None,
                    client_turn_id,
                    now_a,
                ),
            )
            ctx_val = json.dumps(new_context) if new_context is not None else row["last_context_json"]
            title_val = new_title.strip()[:120] if new_title else row["title"]
            con.execute(
                "UPDATE conversations SET last_context_json = ?, title = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (ctx_val, title_val, now_a, conversation_id, user_id),
            )
            con.commit()
        return self.get_conversation(conversation_id, user_id)

    def update_conversation(self, conversation_id: str, user_id: str, title: str) -> dict | None:
        now = _utc_now()
        with closing(self._connect()) as con:
            cur = con.execute(
                "UPDATE conversations SET title = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (title.strip(), now, conversation_id, user_id),
            )
            con.commit()
            if cur.rowcount == 0:
                return None
        return self.get_conversation(conversation_id, user_id)

    def delete_conversation(self, conversation_id: str, user_id: str) -> bool:
        with closing(self._connect()) as con:
            cur = con.execute(
                "DELETE FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            )
            con.commit()
            return cur.rowcount > 0

    # ---------------- Watchlists ---------------- #

    def list_watchlists(self, user_id: str) -> list[dict]:
        with closing(self._connect()) as con:
            rows = con.execute(
                """
                SELECT id, name, tickers_json, years_json, snapshot_id, updated_at
                FROM watchlists
                WHERE user_id = ?
                ORDER BY updated_at DESC, name ASC
                """,
                (user_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "name": r["name"],
                "tickers": json.loads(r["tickers_json"]),
                "fiscal_years": json.loads(r["years_json"]),
                "snapshot_id": r["snapshot_id"],
                "updated_at": r["updated_at"],
            }
            for r in rows
        ]

    def create_watchlist(
        self,
        name: str,
        tickers: list[str],
        fiscal_years: list[int],
        snapshot_id: str,
        user_id: str = "",
    ) -> dict:
        wid = uuid.uuid4().hex[:16]
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                "INSERT INTO watchlists (id, user_id, name, tickers_json, years_json, snapshot_id, updated_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (wid, user_id, name.strip(), json.dumps(tickers), json.dumps(fiscal_years), snapshot_id, now),
            )
            con.commit()
        return {
            "id": wid,
            "name": name.strip(),
            "tickers": tickers,
            "fiscal_years": fiscal_years,
            "snapshot_id": snapshot_id,
            "updated_at": now,
        }

    def delete_watchlist(self, watchlist_id: str, user_id: str) -> bool:
        with closing(self._connect()) as con:
            cur = con.execute("DELETE FROM watchlists WHERE id = ? AND user_id = ?", (watchlist_id, user_id))
            con.commit()
            return cur.rowcount > 0

    # ---------------- Bounded Provenance Caches ---------------- #

    def cache_query_result(
        self,
        request_id: str,
        snapshot_id: str,
        snapshot_fingerprint: str,
        dataset_kind: str,
        payload: dict,
        user_id: str = "",
        max_rows: int = 200,
    ) -> None:
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT OR REPLACE INTO query_cache (request_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (request_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, json.dumps(payload, ensure_ascii=False), now),
            )
            con.execute(
                """
                DELETE FROM query_cache
                WHERE user_id = ?
                  AND request_id NOT IN (
                      SELECT request_id FROM query_cache WHERE user_id = ? ORDER BY created_at DESC LIMIT ?
                  )
                """,
                (user_id, user_id, max_rows),
            )
            con.commit()

    def get_cached_query_result(self, request_id: str, user_id: str | None = None) -> dict | None:
        with closing(self._connect()) as con:
            if user_id is not None:
                row = con.execute(
                    "SELECT request_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at FROM query_cache WHERE request_id = ? AND user_id = ?",
                    (request_id, user_id),
                ).fetchone()
            else:
                row = con.execute(
                    "SELECT request_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at FROM query_cache WHERE request_id = ?",
                    (request_id,),
                ).fetchone()
        if not row:
            return None
        return {
            "request_id": row["request_id"],
            "user_id": row["user_id"],
            "snapshot_id": row["snapshot_id"],
            "snapshot_fingerprint": row["snapshot_fingerprint"],
            "dataset_kind": row["dataset_kind"],
            "payload": json.loads(row["payload_json"]),
            "created_at": row["created_at"],
        }

    def cache_screening_result(
        self,
        screening_id: str,
        snapshot_id: str,
        snapshot_fingerprint: str,
        dataset_kind: str,
        payload: dict,
        user_id: str = "",
        max_rows: int = 100,
    ) -> None:
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT OR REPLACE INTO screening_cache (screening_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (screening_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, json.dumps(payload, ensure_ascii=False), now),
            )
            con.execute(
                """
                DELETE FROM screening_cache
                WHERE user_id = ?
                  AND screening_id NOT IN (
                      SELECT screening_id FROM screening_cache WHERE user_id = ? ORDER BY created_at DESC LIMIT ?
                  )
                """,
                (user_id, user_id, max_rows),
            )
            con.commit()

    def get_cached_screening_result(self, screening_id: str, user_id: str | None = None) -> dict | None:
        with closing(self._connect()) as con:
            if user_id is not None:
                row = con.execute(
                    "SELECT screening_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at FROM screening_cache WHERE screening_id = ? AND user_id = ?",
                    (screening_id, user_id),
                ).fetchone()
            else:
                row = con.execute(
                    "SELECT screening_id, user_id, snapshot_id, snapshot_fingerprint, dataset_kind, payload_json, created_at FROM screening_cache WHERE screening_id = ?",
                    (screening_id,),
                ).fetchone()
        if not row:
            return None
        return {
            "screening_id": row["screening_id"],
            "user_id": row["user_id"],
            "snapshot_id": row["snapshot_id"],
            "snapshot_fingerprint": row["snapshot_fingerprint"],
            "dataset_kind": row["dataset_kind"],
            "payload": json.loads(row["payload_json"]),
            "created_at": row["created_at"],
        }

    # ---------------- Research Memos ---------------- #

    def create_memo(
        self,
        title: str,
        template: str,
        snapshot_id: str,
        snapshot_fingerprint: str,
        dataset_kind: str,
        scope: dict,
        notes: str = "",
        tags: list[str] | None = None,
        user_id: str = "",
    ) -> dict:
        mid = uuid.uuid4().hex[:16]
        now = _utc_now()
        clean_tags = [t.strip() for t in (tags or []) if t.strip()][:12]
        with closing(self._connect()) as con:
            con.execute(
                """
                INSERT INTO memos (id, user_id, title, template, snapshot_id, snapshot_fingerprint, dataset_kind, scope_json, notes, tags_json, created_at, updated_at, schema_version)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    mid,
                    user_id,
                    title.strip(),
                    template,
                    snapshot_id,
                    snapshot_fingerprint,
                    dataset_kind,
                    json.dumps(scope),
                    notes,
                    json.dumps(clean_tags),
                    now,
                    now,
                    MEMO_SCHEMA_VERSION,
                ),
            )
            con.commit()
        return self.get_memo(mid, user_id=user_id)

    def list_memos(self, user_id: str) -> list[dict]:
        with closing(self._connect()) as con:
            rows = con.execute(
                """
                SELECT m.id, m.title, m.template, m.snapshot_id, m.snapshot_fingerprint, m.dataset_kind,
                       m.scope_json, m.notes, m.tags_json, m.created_at, m.updated_at, m.schema_version,
                       COUNT(i.id) AS item_count
                FROM memos m
                LEFT JOIN memo_items i ON i.memo_id = m.id
                WHERE m.user_id = ?
                GROUP BY m.id
                ORDER BY m.updated_at DESC
                """,
                (user_id,),
            ).fetchall()
        return [
            {
                "id": r["id"],
                "title": r["title"],
                "template": r["template"],
                "snapshot_id": r["snapshot_id"],
                "snapshot_fingerprint": r["snapshot_fingerprint"],
                "dataset_kind": r["dataset_kind"],
                "scope": json.loads(r["scope_json"]),
                "notes": r["notes"],
                "tags": json.loads(r["tags_json"]),
                "created_at": r["created_at"],
                "updated_at": r["updated_at"],
                "schema_version": r["schema_version"],
                "item_count": r["item_count"],
            }
            for r in rows
        ]

    def get_memo(self, memo_id: str, user_id: str | None = None) -> dict | None:
        with closing(self._connect()) as con:
            if user_id is not None:
                m = con.execute("SELECT * FROM memos WHERE id = ? AND user_id = ?", (memo_id, user_id)).fetchone()
            else:
                m = con.execute("SELECT * FROM memos WHERE id = ?", (memo_id,)).fetchone()
            if not m:
                return None
            items = con.execute(
                "SELECT id, memo_id, item_type, source_request_id, payload_json, created_at FROM memo_items WHERE memo_id = ? ORDER BY created_at ASC",
                (memo_id,),
            ).fetchall()
        return {
            "id": m["id"],
            "user_id": m["user_id"],
            "title": m["title"],
            "template": m["template"],
            "snapshot_id": m["snapshot_id"],
            "snapshot_fingerprint": m["snapshot_fingerprint"],
            "dataset_kind": m["dataset_kind"],
            "scope": json.loads(m["scope_json"]),
            "notes": m["notes"],
            "tags": json.loads(m["tags_json"]),
            "created_at": m["created_at"],
            "updated_at": m["updated_at"],
            "schema_version": m["schema_version"],
            "items": [
                {
                    "id": it["id"],
                    "memo_id": it["memo_id"],
                    "item_type": it["item_type"],
                    "source_request_id": it["source_request_id"],
                    "payload": json.loads(it["payload_json"]),
                    "created_at": it["created_at"],
                }
                for it in items
            ],
        }

    def update_memo(
        self,
        memo_id: str,
        user_id: str,
        title: str | None = None,
        notes: str | None = None,
        tags: list[str] | None = None,
    ) -> dict | None:
        existing = self.get_memo(memo_id, user_id=user_id)
        if not existing:
            return None
        new_title = title.strip() if title is not None else existing["title"]
        new_notes = notes if notes is not None else existing["notes"]
        new_tags = [t.strip() for t in tags if t.strip()][:12] if tags is not None else existing["tags"]
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                "UPDATE memos SET title = ?, notes = ?, tags_json = ?, updated_at = ? WHERE id = ? AND user_id = ?",
                (new_title, new_notes, json.dumps(new_tags), now, memo_id, user_id),
            )
            con.commit()
        return self.get_memo(memo_id, user_id=user_id)

    def add_memo_item(
        self,
        memo_id: str,
        item_type: str,
        source_request_id: str | None,
        payload: dict,
        user_id: str | None = None,
    ) -> dict | None:
        if not self.get_memo(memo_id, user_id=user_id):
            return None
        iid = uuid.uuid4().hex[:16]
        now = _utc_now()
        with closing(self._connect()) as con:
            con.execute(
                "INSERT INTO memo_items (id, memo_id, item_type, source_request_id, payload_json, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                (iid, memo_id, item_type, source_request_id, json.dumps(payload, ensure_ascii=False), now),
            )
            con.execute("UPDATE memos SET updated_at = ? WHERE id = ?", (now, memo_id))
            con.commit()
        return {
            "id": iid,
            "memo_id": memo_id,
            "item_type": item_type,
            "source_request_id": source_request_id,
            "payload": payload,
            "created_at": now,
        }

    def delete_memo_item(self, memo_id: str, item_id: str, user_id: str) -> bool:
        if not self.get_memo(memo_id, user_id=user_id):
            return False
        now = _utc_now()
        with closing(self._connect()) as con:
            cur = con.execute("DELETE FROM memo_items WHERE id = ? AND memo_id = ?", (item_id, memo_id))
            if cur.rowcount > 0:
                con.execute("UPDATE memos SET updated_at = ? WHERE id = ?", (now, memo_id))
            con.commit()
            return cur.rowcount > 0

    def delete_memo(self, memo_id: str, user_id: str) -> bool:
        with closing(self._connect()) as con:
            cur = con.execute("DELETE FROM memos WHERE id = ? AND user_id = ?", (memo_id, user_id))
            con.commit()
            return cur.rowcount > 0
