from __future__ import annotations

from dataclasses import asdict, dataclass, field
from typing import Optional

# --- Lifecycle status (mục 16.1) ---
STATUS_ACTIVE = "active"
STATUS_COLD = "cold"
STATUS_EXPIRED = "expired"

# --- Event types (mục 7.3) ---
EVENT_CREATED = "created"
EVENT_RETRIEVED = "retrieved"
EVENT_UPDATED = "updated"
EVENT_EXPIRED = "expired"
EVENT_MARKED_COLD = "marked_cold"
EVENT_PROMOTED_HOT = "promoted_hot"
EVENT_DUPLICATE = "duplicate_detected"
EVENT_CONFLICT = "conflict_detected"


@dataclass
class MemoryUnit:
    """Đơn vị bộ nhớ (bản rút gọn của MemCube): gồm payload + metadata.

    Field được nhóm theo mục 6.2 của tài liệu tuần 2:
    A - Identity, B - Payload, C - Source/provenance, D - Lifecycle, E - Retrieval/scheduling.
    """

    # A. Identity
    memory_id: str
    content_hash: str = ""
    embedding_id: str = ""
    version: int = 1

    # B. Payload
    content: str = ""
    memory_type: str = "plaintext"

    # C. Source / provenance
    source_type: str = ""  # "docx" | "faq"
    source_file: str = ""
    source_path: str = ""
    section_title: str = ""
    row_index: Optional[int] = None
    sheet_name: str = ""
    question: str = ""
    answer: str = ""
    topic: str = "unknown"

    # D. Lifecycle
    status: str = STATUS_ACTIVE
    ttl_until: Optional[str] = None
    created_at: str = ""
    updated_at: str = ""
    last_used: Optional[str] = None
    usage_count: int = 0

    # E. Retrieval / scheduling
    priority: int = 0
    is_hot: int = 0
    retrieval_count: int = 0

    def as_dict(self) -> dict:
        return asdict(self)


@dataclass
class MemoryUnitResult:
    """Kết quả trả về từ Retriever/MemoryManager.find_memory (mục 13.2)."""

    memory_id: str
    content: str
    score: float
    source_file: str
    source_type: str
    section_title: str
    topic: str
    status: str
    version: int
    sheet_name: str = ""
    row_index: Optional[int] = None
