from __future__ import annotations

import sqlite3
from typing import List

from ..memory import db as db_module
from ..memory.schema import STATUS_COLD, STATUS_EXPIRED, MemoryUnitResult
from .vector_store import VectorStore

FAQ_BONUS = 0.05
COLD_PENALTY = 0.05


class Retriever(object):
    """Chỉ lo việc search + scoring (mục 13). Không đụng usage_count/event log -
    những side-effect đó thuộc về MemoryManager.find_memory (mục 11.3), để tránh
    hai nơi cùng làm một việc (xem ghi chú nhận xét tài liệu tuần 2).
    """

    def __init__(self, vector_store: VectorStore, conn: sqlite3.Connection, include_cold: bool = True):
        self.vector_store = vector_store
        self.conn = conn
        self.include_cold = include_cold

    def retrieve(self, query: str, top_k: int = 5) -> List[MemoryUnitResult]:
        # Lấy dư ứng viên vì sẽ loại bớt expired/cold ở bước sau.
        candidates = self.vector_store.search(query, top_k=max(top_k * 3, top_k))
        if not candidates:
            return []

        rows = db_module.get_many_by_ids(self.conn, [c["memory_id"] for c in candidates])
        row_by_id = {r["memory_id"]: r for r in rows}

        scored = []
        for cand in candidates:
            row = row_by_id.get(cand["memory_id"])
            if row is None or row["status"] == STATUS_EXPIRED:
                continue  # tuyệt đối không dùng expired
            if row["status"] == STATUS_COLD and not self.include_cold:
                continue

            score = cand["similarity"]
            if row["source_type"] == "faq":
                score += FAQ_BONUS
            if row["status"] == STATUS_COLD:
                score -= COLD_PENALTY

            scored.append((score, row))

        scored.sort(key=lambda x: x[0], reverse=True)

        return [
            MemoryUnitResult(
                memory_id=row["memory_id"],
                content=row["content"],
                score=round(score, 4),
                source_file=row["source_file"],
                source_type=row["source_type"],
                section_title=row["section_title"] or "",
                topic=row["topic"] or "unknown",
                status=row["status"],
                version=row["version"],
                sheet_name=row["sheet_name"] or "",
                row_index=row["row_index"],
            )
            for score, row in scored[:top_k]
        ]
