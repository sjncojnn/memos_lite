from __future__ import annotations

from datetime import datetime
from typing import List, Optional, Tuple

from . import db as db_module
from .schema import (
    EVENT_CREATED,
    EVENT_DUPLICATE,
    EVENT_EXPIRED,
    EVENT_MARKED_COLD,
    EVENT_PROMOTED_HOT,
    EVENT_RETRIEVED,
    EVENT_UPDATED,
    STATUS_ACTIVE,
    STATUS_COLD,
    STATUS_EXPIRED,
    MemoryUnit,
    MemoryUnitResult,
)
from ..ingestion.cleaner import content_hash as compute_hash
from ..retrieval.retriever import Retriever
from ..retrieval.vector_store import VectorStore


def now_iso() -> str:
    return datetime.utcnow().isoformat()


class MemoryManager:
    """Lớp trung tâm duy nhất để thao tác với memory.

    QA/retriever không được gọi thẳng SQLite hay Chroma (nguyên tắc thiết kế #1, #2, #3).
    `vector_store` có thể được inject (dùng cho test) - mặc định sẽ tạo VectorStore thật.
    """

    def __init__(self, db_path: str, chroma_path: str, embedder=None, vector_store: Optional[VectorStore] = None):
        self.conn = db_module.init_db(db_path)
        self.vector_store = vector_store or VectorStore(chroma_path, embedder=embedder)
        self.retriever = Retriever(self.vector_store, self.conn)

    # ---------------------------------------------------------------- ADD --
    def add_memory(self, unit: MemoryUnit) -> Tuple[MemoryUnit, bool]:
        """Thêm một MemoryUnit. Trả về (memory, is_new) (mục 11.2)."""
        if not unit.content_hash:
            unit.content_hash = compute_hash(unit.content)

        existing = db_module.get_by_hash(self.conn, unit.content_hash)
        if existing is not None:
            self.log_event(existing["memory_id"], EVENT_DUPLICATE, f"trùng nội dung với {unit.memory_id}")
            return self._row_to_unit(existing), False

        now = now_iso()
        unit.created_at = unit.created_at or now
        unit.updated_at = now

        db_module.insert_memory(self.conn, unit.as_dict())
        self.vector_store.add(
            unit.memory_id,
            unit.content,
            metadata={
                "memory_id": unit.memory_id,
                "source_type": unit.source_type,
                "source_file": unit.source_file,
                "topic": unit.topic,
            },
        )
        db_module.update_fields(self.conn, unit.memory_id, {"embedding_id": unit.memory_id})
        self.log_event(unit.memory_id, EVENT_CREATED, f"source={unit.source_file}")
        return unit, True

    def add_memories(self, units: List[MemoryUnit]) -> dict:
        """Thêm nhiều MemoryUnit, trả về summary counts để in báo cáo ingest."""
        created, duplicates, failed = 0, 0, 0
        for unit in units:
            try:
                _, is_new = self.add_memory(unit)
                created += int(is_new)
                duplicates += int(not is_new)
            except Exception:
                failed += 1
        return {"created": created, "duplicates": duplicates, "failed": failed, "total": len(units)}

    # --------------------------------------------------------------- FIND --
    def find_memory(self, query: str, top_k: int = 5) -> List[MemoryUnitResult]:
        """Search + cập nhật usage_count/last_used + ghi event retrieved (mục 11.3)."""
        results = self.retriever.retrieve(query, top_k=top_k)
        now = now_iso()
        for r in results:
            row = db_module.get_by_id(self.conn, r.memory_id)
            if row is None:
                continue
            usage = (row["usage_count"] or 0) + 1
            db_module.update_fields(self.conn, r.memory_id, {"usage_count": usage, "last_used": now})
            self.log_event(r.memory_id, EVENT_RETRIEVED, f"query={query[:80]}")
        return results

    def get_memory(self, memory_id: str) -> Optional[MemoryUnit]:
        row = db_module.get_by_id(self.conn, memory_id)
        return self._row_to_unit(row) if row else None

    # ------------------------------------------------------------- UPDATE --
    def update_memory(self, memory_id: str, new_content: str, reason: str = "") -> Optional[MemoryUnit]:
        """Update nội dung: lưu bản cũ, tăng version, re-embed (mục 11.4)."""
        row = db_module.get_by_id(self.conn, memory_id)
        if row is None:
            return None

        now = now_iso()
        db_module.insert_version(
            self.conn, memory_id, row["version"], row["content"], now, reason, row["content_hash"]
        )

        new_hash = compute_hash(new_content)
        new_version = (row["version"] or 1) + 1
        db_module.update_fields(
            self.conn,
            memory_id,
            {"content": new_content, "content_hash": new_hash, "version": new_version, "updated_at": now},
        )
        self.vector_store.update(
            memory_id,
            new_content,
            metadata={
                "memory_id": memory_id,
                "source_type": row["source_type"],
                "source_file": row["source_file"],
                "topic": row["topic"],
            },
        )
        self.log_event(memory_id, EVENT_UPDATED, reason or "content updated")
        return self.get_memory(memory_id)

    # ----------------------------------------------------------- LIFECYCLE --
    def expire_memory(self, memory_id: str, reason: str = "") -> None:
        """Không xoá vật lý khỏi Chroma ngay, chỉ đổi status (mục 11.5)."""
        db_module.update_fields(self.conn, memory_id, {"status": STATUS_EXPIRED, "updated_at": now_iso()})
        self.log_event(memory_id, EVENT_EXPIRED, reason or "expired manually")

    def mark_cold(self, memory_id: str) -> None:
        db_module.update_fields(self.conn, memory_id, {"status": STATUS_COLD, "updated_at": now_iso()})
        self.log_event(memory_id, EVENT_MARKED_COLD, "marked cold")

    def promote_hot(self, memory_id: str) -> None:
        db_module.update_fields(
            self.conn, memory_id, {"status": STATUS_ACTIVE, "is_hot": 1, "updated_at": now_iso()}
        )
        self.log_event(memory_id, EVENT_PROMOTED_HOT, "promoted to hot/active")

    def log_event(self, memory_id: str, event_type: str, detail: str = "") -> None:
        db_module.insert_event(self.conn, memory_id, event_type, now_iso(), detail)

    # ------------------------------------------------------------- helpers --
    @staticmethod
    def _row_to_unit(row) -> MemoryUnit:
        d = dict(row)
        known_fields = MemoryUnit.__dataclass_fields__
        return MemoryUnit(**{k: v for k, v in d.items() if k in known_fields})
