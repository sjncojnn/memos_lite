from __future__ import annotations

import sqlite3
from datetime import datetime, timedelta

from . import db as db_module
from .schema import EVENT_EXPIRED, EVENT_MARKED_COLD, STATUS_ACTIVE, STATUS_COLD, STATUS_EXPIRED


def now_iso() -> str:
    return datetime.utcnow().isoformat()


def refresh_lifecycle(
    conn: sqlite3.Connection,
    cold_after_days: int = 60,
    cold_usage_threshold: int = 2,
) -> dict:
    """Quét toàn bộ memory và cập nhật status theo TTL + cold rule (mục 16.2, 16.3).

    Nên chạy định kỳ (cron) hoặc thủ công qua scripts/refresh_lifecycle.py.
    """
    now = now_iso()
    expired_count = 0
    cold_count = 0

    # 1) Hết hạn theo TTL -> expired, bất kể đang active hay cold.
    for row in db_module.list_expired_by_ttl(conn, now):
        db_module.update_fields(conn, row["memory_id"], {"status": STATUS_EXPIRED, "updated_at": now})
        db_module.insert_event(conn, row["memory_id"], EVENT_EXPIRED, now, "ttl expired")
        expired_count += 1

    # 2) Active nhưng lâu không dùng và usage_count thấp -> cold.
    cold_cutoff = (datetime.utcnow() - timedelta(days=cold_after_days)).isoformat()
    for row in db_module.list_active(conn):
        if row["status"] != STATUS_ACTIVE:
            continue
        last_used = row["last_used"] or row["created_at"] or now
        if last_used < cold_cutoff and (row["usage_count"] or 0) < cold_usage_threshold:
            db_module.update_fields(conn, row["memory_id"], {"status": STATUS_COLD, "updated_at": now})
            db_module.insert_event(conn, row["memory_id"], EVENT_MARKED_COLD, now, "inactive too long")
            cold_count += 1

    return {"expired": expired_count, "marked_cold": cold_count}
