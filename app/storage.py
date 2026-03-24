from __future__ import annotations

import hashlib
import sqlite3
from datetime import datetime, timezone

from app.models import GeneratedPost, NewsItem


class Storage:
    def __init__(self, db_path: str) -> None:
        self.conn = sqlite3.connect(db_path)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        self.conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS posts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                day_index INTEGER NOT NULL,
                slot TEXT NOT NULL,
                post_number TEXT NOT NULL UNIQUE,
                topic_signature TEXT NOT NULL,
                title TEXT NOT NULL,
                body TEXT NOT NULL,
                image_url TEXT,
                source_urls TEXT,
                linkedin_post_id TEXT,
                telegram_message_id TEXT,
                created_at TEXT NOT NULL
            );

            CREATE TABLE IF NOT EXISTS seen_articles (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                url_hash TEXT NOT NULL UNIQUE,
                title_sig TEXT NOT NULL,
                created_at TEXT NOT NULL
            );
            """
        )
        self.conn.commit()

    def compute_sig(self, text: str) -> str:
        return hashlib.sha256(text.lower().strip().encode("utf-8")).hexdigest()

    def is_article_seen(self, item: NewsItem) -> bool:
        url_hash = self.compute_sig(item.url)
        row = self.conn.execute("SELECT 1 FROM seen_articles WHERE url_hash=?", (url_hash,)).fetchone()
        return bool(row)

    def mark_article_seen(self, item: NewsItem) -> None:
        self.conn.execute(
            "INSERT OR IGNORE INTO seen_articles (url_hash, title_sig, created_at) VALUES (?, ?, ?)",
            (
                self.compute_sig(item.url),
                self.compute_sig(item.title),
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()

    def get_next_post_number(self, slot: str) -> str:
        slot_map = {"morning": 1, "evening": 2, "night": 3}
        row = self.conn.execute("SELECT day_index, slot FROM posts ORDER BY id DESC LIMIT 1").fetchone()
        if not row:
            return f"1.{slot_map[slot]}"

        last_day = int(row["day_index"])
        last_slot = row["slot"]
        if slot == "morning" and last_slot == "night":
            day = last_day + 1
        else:
            day = last_day

        # Ensure unique post_number even if a slot is re-run manually.
        # If today's slot already exists, move to next day for this slot.
        slot_index = slot_map[slot]
        while self.conn.execute(
            "SELECT 1 FROM posts WHERE post_number=? LIMIT 1",
            (f"{day}.{slot_index}",),
        ).fetchone():
            day += 1
        return f"{day}.{slot_index}"

    def is_topic_repeated(self, signature: str, lookback: int = 30) -> bool:
        rows = self.conn.execute(
            "SELECT topic_signature FROM posts ORDER BY id DESC LIMIT ?",
            (lookback,),
        ).fetchall()
        return any(r["topic_signature"] == signature for r in rows)

    def save_post(self, day_index: int, post: GeneratedPost, topic_signature: str, linkedin_id: str = "", telegram_id: str = "") -> None:
        self.conn.execute(
            """
            INSERT INTO posts (
                day_index, slot, post_number, topic_signature, title, body, image_url, source_urls,
                linkedin_post_id, telegram_message_id, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                day_index,
                post.slot,
                post.post_number,
                topic_signature,
                post.headline,
                post.body,
                post.image_url,
                "\n".join(post.source_urls),
                linkedin_id,
                telegram_id,
                datetime.now(timezone.utc).isoformat(),
            ),
        )
        self.conn.commit()

    def get_day_from_post_number(self, post_number: str) -> int:
        return int(post_number.split(".")[0])
