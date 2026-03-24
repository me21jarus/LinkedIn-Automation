"""SQLite persistence layer for tokens and posting history."""

from __future__ import annotations

import logging
import sqlite3
import threading
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


@dataclass(slots=True)
class LinkedInToken:
    access_token: str
    refresh_token: str
    expires_at: int
    scope: str
    token_type: str
    updated_at: int


class Database:
    """Thin SQLite helper with thread-safe methods."""

    def __init__(self, db_path: str) -> None:
        self._db_path = Path(db_path)
        if self._db_path.parent and str(self._db_path.parent) != ".":
            self._db_path.parent.mkdir(parents=True, exist_ok=True)

        self._lock = threading.RLock()
        self._conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row

    @staticmethod
    def _now_ts() -> int:
        return int(time.time())

    def initialize(self) -> None:
        """Create all required tables."""

        with self._lock:
            self._conn.executescript(
                """
                PRAGMA journal_mode=WAL;

                CREATE TABLE IF NOT EXISTS oauth_tokens (
                    provider TEXT PRIMARY KEY,
                    access_token TEXT NOT NULL,
                    refresh_token TEXT NOT NULL DEFAULT '',
                    expires_at INTEGER NOT NULL,
                    scope TEXT NOT NULL DEFAULT '',
                    token_type TEXT NOT NULL DEFAULT 'Bearer',
                    updated_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS oauth_states (
                    state TEXT PRIMARY KEY,
                    provider TEXT NOT NULL,
                    created_at INTEGER NOT NULL,
                    expires_at INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS posting_days (
                    post_date TEXT PRIMARY KEY,
                    day_index INTEGER NOT NULL
                );

                CREATE TABLE IF NOT EXISTS posts (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    post_date TEXT NOT NULL,
                    category_key TEXT NOT NULL,
                    category_label TEXT NOT NULL,
                    daily_sequence INTEGER NOT NULL,
                    post_number TEXT NOT NULL,
                    topic_hash TEXT NOT NULL,
                    topic_title TEXT NOT NULL,
                    news_url TEXT NOT NULL DEFAULT '',
                    content TEXT NOT NULL DEFAULT '',
                    image_url TEXT NOT NULL DEFAULT '',
                    linkedin_post_urn TEXT NOT NULL DEFAULT '',
                    linkedin_activity_urn TEXT NOT NULL DEFAULT '',
                    linkedin_share_url TEXT NOT NULL DEFAULT '',
                    telegram_message_id TEXT NOT NULL DEFAULT '',
                    status TEXT NOT NULL,
                    error_message TEXT NOT NULL DEFAULT '',
                    created_at INTEGER NOT NULL,
                    updated_at INTEGER NOT NULL,
                    UNIQUE(post_date, topic_hash)
                );
                """
            )
            self._conn.commit()

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # --------------------------- LinkedIn Token Methods --------------------------- #
    def upsert_linkedin_token(
        self,
        access_token: str,
        refresh_token: str,
        expires_in: int,
        scope: str = "",
        token_type: str = "Bearer",
    ) -> LinkedInToken:
        now_ts = self._now_ts()
        adjusted_expiry = max(int(expires_in) - 60, 60)
        expires_at = now_ts + adjusted_expiry

        with self._lock:
            self._conn.execute(
                """
                INSERT INTO oauth_tokens (provider, access_token, refresh_token, expires_at, scope, token_type, updated_at)
                VALUES ('linkedin', ?, ?, ?, ?, ?, ?)
                ON CONFLICT(provider)
                DO UPDATE SET
                    access_token = excluded.access_token,
                    refresh_token = excluded.refresh_token,
                    expires_at = excluded.expires_at,
                    scope = excluded.scope,
                    token_type = excluded.token_type,
                    updated_at = excluded.updated_at
                """,
                (access_token, refresh_token, expires_at, scope, token_type, now_ts),
            )
            self._conn.commit()

        return LinkedInToken(
            access_token=access_token,
            refresh_token=refresh_token,
            expires_at=expires_at,
            scope=scope,
            token_type=token_type,
            updated_at=now_ts,
        )

    def get_linkedin_token(self) -> LinkedInToken | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT access_token, refresh_token, expires_at, scope, token_type, updated_at FROM oauth_tokens WHERE provider = 'linkedin'"
            ).fetchone()

        if not row:
            return None

        return LinkedInToken(
            access_token=row["access_token"],
            refresh_token=row["refresh_token"],
            expires_at=int(row["expires_at"]),
            scope=row["scope"],
            token_type=row["token_type"],
            updated_at=int(row["updated_at"]),
        )

    def save_oauth_state(self, provider: str, state: str, ttl_seconds: int = 600) -> None:
        now_ts = self._now_ts()
        with self._lock:
            self._conn.execute(
                "DELETE FROM oauth_states WHERE expires_at < ?",
                (now_ts,),
            )
            self._conn.execute(
                """
                INSERT INTO oauth_states (state, provider, created_at, expires_at)
                VALUES (?, ?, ?, ?)
                ON CONFLICT(state) DO UPDATE SET
                    provider = excluded.provider,
                    created_at = excluded.created_at,
                    expires_at = excluded.expires_at
                """,
                (state, provider, now_ts, now_ts + ttl_seconds),
            )
            self._conn.commit()

    def consume_oauth_state(self, provider: str, state: str) -> bool:
        now_ts = self._now_ts()
        with self._lock:
            row = self._conn.execute(
                """
                SELECT state
                FROM oauth_states
                WHERE state = ?
                  AND provider = ?
                  AND expires_at >= ?
                """,
                (state, provider, now_ts),
            ).fetchone()

            if not row:
                return False

            self._conn.execute(
                "DELETE FROM oauth_states WHERE state = ?",
                (state,),
            )
            self._conn.commit()

        return True

    # --------------------------- Post Lifecycle Methods --------------------------- #
    def create_post_draft(
        self,
        post_date: str,
        category_key: str,
        category_label: str,
        topic_hash: str,
        topic_title: str,
        news_url: str,
    ) -> dict[str, Any] | None:
        """
        Create a draft row and reserve the next post number.

        Returns None when the topic already exists for the same day.
        """

        now_ts = self._now_ts()
        with self._lock:
            cur = self._conn.cursor()

            existing_day = cur.execute(
                "SELECT day_index FROM posting_days WHERE post_date = ?", (post_date,)
            ).fetchone()
            if existing_day:
                day_index = int(existing_day["day_index"])
            else:
                next_day_idx_row = cur.execute(
                    "SELECT COALESCE(MAX(day_index), 0) + 1 AS next_day_index FROM posting_days"
                ).fetchone()
                day_index = int(next_day_idx_row["next_day_index"])
                cur.execute(
                    "INSERT INTO posting_days (post_date, day_index) VALUES (?, ?)",
                    (post_date, day_index),
                )

            seq_row = cur.execute(
                "SELECT COALESCE(MAX(daily_sequence), 0) + 1 AS next_sequence FROM posts WHERE post_date = ?",
                (post_date,),
            ).fetchone()
            daily_sequence = int(seq_row["next_sequence"])
            post_number = f"{day_index}.{daily_sequence}"

            try:
                cur.execute(
                    """
                    INSERT INTO posts (
                        post_date,
                        category_key,
                        category_label,
                        daily_sequence,
                        post_number,
                        topic_hash,
                        topic_title,
                        news_url,
                        status,
                        created_at,
                        updated_at
                    )
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'DRAFT', ?, ?)
                    """,
                    (
                        post_date,
                        category_key,
                        category_label,
                        daily_sequence,
                        post_number,
                        topic_hash,
                        topic_title,
                        news_url,
                        now_ts,
                        now_ts,
                    ),
                )
            except sqlite3.IntegrityError as exc:
                if "posts.post_date, posts.topic_hash" in str(exc):
                    self._conn.rollback()
                    return None
                raise

            post_id = cur.lastrowid
            self._conn.commit()

        return {
            "id": post_id,
            "post_number": post_number,
            "daily_sequence": daily_sequence,
            "day_index": day_index,
        }

    def category_posted_on_date(self, post_date: str, category_key: str) -> bool:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT 1
                FROM posts
                WHERE post_date = ?
                  AND category_key = ?
                  AND status IN ('DRAFT', 'POSTED')
                LIMIT 1
                """,
                (post_date, category_key),
            ).fetchone()
        return bool(row)

    def get_used_topic_hashes(self, post_date: str) -> set[str]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT topic_hash FROM posts WHERE post_date = ?",
                (post_date,),
            ).fetchall()
        return {str(row["topic_hash"]) for row in rows}

    def update_post_content(self, post_id: int, content: str, image_url: str) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE posts
                SET content = ?, image_url = ?, updated_at = ?
                WHERE id = ?
                """,
                (content, image_url, self._now_ts(), post_id),
            )
            self._conn.commit()

    def mark_post_success(
        self,
        post_id: int,
        linkedin_post_urn: str,
        linkedin_activity_urn: str,
        linkedin_share_url: str,
        telegram_message_id: str,
    ) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE posts
                SET
                    linkedin_post_urn = ?,
                    linkedin_activity_urn = ?,
                    linkedin_share_url = ?,
                    telegram_message_id = ?,
                    status = 'POSTED',
                    error_message = '',
                    updated_at = ?
                WHERE id = ?
                """,
                (
                    linkedin_post_urn,
                    linkedin_activity_urn,
                    linkedin_share_url,
                    telegram_message_id,
                    self._now_ts(),
                    post_id,
                ),
            )
            self._conn.commit()

    def mark_post_failed(self, post_id: int, error_message: str) -> None:
        with self._lock:
            self._conn.execute(
                """
                UPDATE posts
                SET
                    status = 'FAILED',
                    error_message = ?,
                    updated_at = ?
                WHERE id = ?
                """,
                (error_message[:2000], self._now_ts(), post_id),
            )
            self._conn.commit()

    def get_recent_posts(self, limit: int = 20) -> list[dict[str, Any]]:
        with self._lock:
            rows = self._conn.execute(
                """
                SELECT
                    id,
                    post_date,
                    category_key,
                    category_label,
                    post_number,
                    topic_title,
                    news_url,
                    linkedin_share_url,
                    telegram_message_id,
                    status,
                    error_message,
                    created_at,
                    updated_at
                FROM posts
                ORDER BY id DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()

        return [dict(row) for row in rows]
