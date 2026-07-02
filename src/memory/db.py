from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    memory_id TEXT PRIMARY KEY,
    content TEXT NOT NULL,
    memory_type TEXT DEFAULT 'plaintext',
    source_type TEXT,
    source_file TEXT,
    source_path TEXT,
    section_title TEXT,
    sheet_name TEXT,
    row_index INTEGER,
    question TEXT,
    answer TEXT,
    topic TEXT,
    status TEXT DEFAULT 'active',
    priority INTEGER DEFAULT 0,
    is_hot INTEGER DEFAULT 0,
    retrieval_count INTEGER DEFAULT 0,
    version INTEGER DEFAULT 1,
    content_hash TEXT,
    embedding_id TEXT,
    created_at TEXT,
    updated_at TEXT,
    last_used TEXT,
    usage_count INTEGER DEFAULT 0,
    ttl_until TEXT
);

CREATE INDEX IF NOT EXISTS idx_memories_hash ON memories(content_hash);
CREATE INDEX IF NOT EXISTS idx_memories_status ON memories(status);

CREATE TABLE IF NOT EXISTS memory_versions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_id TEXT NOT NULL,
    version INTEGER,
    content TEXT,
    changed_at TEXT,
    change_reason TEXT,
    old_content_hash TEXT
);

CREATE TABLE IF NOT EXISTS memory_events (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    memory_id TEXT,
    event_type TEXT,
    event_time TEXT,
    detail TEXT
);
"""


def get_connection(db_path: str) -> sqlite3.Connection:
    Path(db_path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str) -> sqlite3.Connection:
    conn = get_connection(db_path)
    conn.executescript(SCHEMA)
    conn.commit()
    return conn


def insert_memory(conn: sqlite3.Connection, unit: Dict[str, Any]) -> None:
    cols = list(unit.keys())
    placeholders = ", ".join(["?"] * len(cols))
    sql = f"INSERT INTO memories ({', '.join(cols)}) VALUES ({placeholders})"
    conn.execute(sql, [unit[c] for c in cols])
    conn.commit()


def get_by_hash(conn: sqlite3.Connection, content_hash: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM memories WHERE content_hash = ?", (content_hash,)
    ).fetchone()


def get_by_id(conn: sqlite3.Connection, memory_id: str) -> Optional[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM memories WHERE memory_id = ?", (memory_id,)
    ).fetchone()


def get_many_by_ids(conn: sqlite3.Connection, memory_ids: List[str]) -> List[sqlite3.Row]:
    if not memory_ids:
        return []
    placeholders = ", ".join(["?"] * len(memory_ids))
    return conn.execute(
        f"SELECT * FROM memories WHERE memory_id IN ({placeholders})", memory_ids
    ).fetchall()


def update_fields(conn: sqlite3.Connection, memory_id: str, fields: Dict[str, Any]) -> None:
    if not fields:
        return
    set_clause = ", ".join(f"{k} = ?" for k in fields)
    sql = f"UPDATE memories SET {set_clause} WHERE memory_id = ?"
    conn.execute(sql, list(fields.values()) + [memory_id])
    conn.commit()


def insert_version(
    conn: sqlite3.Connection,
    memory_id: str,
    version: int,
    content: str,
    changed_at: str,
    change_reason: str,
    old_content_hash: str,
) -> None:
    conn.execute(
        "INSERT INTO memory_versions "
        "(memory_id, version, content, changed_at, change_reason, old_content_hash) "
        "VALUES (?, ?, ?, ?, ?, ?)",
        (memory_id, version, content, changed_at, change_reason, old_content_hash),
    )
    conn.commit()


def insert_event(
    conn: sqlite3.Connection, memory_id: str, event_type: str, event_time: str, detail: str = ""
) -> None:
    conn.execute(
        "INSERT INTO memory_events (memory_id, event_type, event_time, detail) VALUES (?, ?, ?, ?)",
        (memory_id, event_type, event_time, detail),
    )
    conn.commit()


def list_active(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    """Tất cả memory chưa expired (dùng cho dedup/conflict scan)."""
    return conn.execute("SELECT * FROM memories WHERE status != 'expired'").fetchall()


def list_all(conn: sqlite3.Connection) -> List[sqlite3.Row]:
    return conn.execute("SELECT * FROM memories").fetchall()


def list_expired_by_ttl(conn: sqlite3.Connection, now_iso: str) -> List[sqlite3.Row]:
    return conn.execute(
        "SELECT * FROM memories WHERE ttl_until IS NOT NULL AND ttl_until != '' "
        "AND ttl_until < ? AND status != 'expired'",
        (now_iso,),
    ).fetchall()
