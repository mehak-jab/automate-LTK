"""SQLite storage for post ideas."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path

from .planner import PostIdea

SCHEMA = """
CREATE TABLE IF NOT EXISTS ideas (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    week_start TEXT NOT NULL,
    post_date TEXT NOT NULL,
    title TEXT NOT NULL,
    event TEXT NOT NULL,
    format TEXT NOT NULL,
    hook TEXT NOT NULL,
    caption TEXT NOT NULL,
    hashtags TEXT NOT NULL,          -- JSON list
    product_searches TEXT NOT NULL,  -- JSON list
    why TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'suggested',  -- suggested, approved, skipped
    ltk_link TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""

STATUSES = {"suggested", "approved", "skipped"}


def connect(path: Path | str) -> sqlite3.Connection:
    conn = sqlite3.connect(path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.executescript(SCHEMA)
    return conn


def save_ideas(conn: sqlite3.Connection, week_start: str, ideas: list[PostIdea]) -> None:
    with conn:
        conn.executemany(
            """INSERT INTO ideas (week_start, post_date, title, event, format, hook,
                   caption, hashtags, product_searches, why)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            [
                (
                    week_start, i.post_date, i.title, i.event, i.format.value, i.hook,
                    i.caption, json.dumps(i.hashtags), json.dumps(i.product_searches), i.why,
                )
                for i in ideas
            ],
        )


def _row(r: sqlite3.Row) -> dict:
    d = dict(r)
    d["hashtags"] = json.loads(d["hashtags"])
    d["product_searches"] = json.loads(d["product_searches"])
    return d


def list_ideas(conn: sqlite3.Connection, week_start: str) -> list[dict]:
    rows = conn.execute(
        "SELECT * FROM ideas WHERE week_start = ? ORDER BY post_date, id", (week_start,)
    ).fetchall()
    return [_row(r) for r in rows]


def update_idea(
    conn: sqlite3.Connection,
    idea_id: int,
    status: str | None = None,
    caption: str | None = None,
    ltk_link: str | None = None,
) -> None:
    fields, values = [], []
    if status is not None:
        if status not in STATUSES:
            raise ValueError(f"Unknown status: {status}")
        fields.append("status = ?")
        values.append(status)
    if caption is not None:
        fields.append("caption = ?")
        values.append(caption)
    if ltk_link is not None:
        fields.append("ltk_link = ?")
        values.append(ltk_link.strip())
    if not fields:
        return
    with conn:
        conn.execute(f"UPDATE ideas SET {', '.join(fields)} WHERE id = ?", (*values, idea_id))
