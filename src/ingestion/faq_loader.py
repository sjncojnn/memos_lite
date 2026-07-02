from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List

import pandas as pd

from ..memory.schema import MemoryUnit
from .cleaner import content_hash, infer_topic, normalize_text, stable_id

# Tên cột logic -> các biến thể tên cột có thể gặp (mục 9.4), so khớp không phân biệt hoa/thường.
COLUMN_ALIASES = {
    "question": ["question", "câu hỏi", "cau hoi", "hỏi", "hoi"],
    "answer": ["answer", "câu trả lời", "cau tra loi", "đáp án", "dap an", "trả lời", "tra loi"],
    "category": ["category", "nhóm", "nhom", "chủ đề", "chu de", "topic", "phân loại", "phan loai"],
    "subcategory": ["subcategory", "phân loại con", "phan loai con", "nhóm con", "nhom con"],
}


def _resolve_columns(columns: List[str]) -> dict:
    resolved = {}
    lowered = {c: str(c).strip().lower() for c in columns}
    for field, aliases in COLUMN_ALIASES.items():
        for col, low in lowered.items():
            if low in aliases:
                resolved[field] = col
                break
    return resolved


def build_memory_units_from_faq(path: Path) -> List[MemoryUnit]:
    """Pipeline mục 9.3: đọc mọi sheet -> nhận diện cột -> tạo 1 MemoryUnit / dòng hợp lệ."""
    path = Path(path)
    xls = pd.ExcelFile(path)
    now = datetime.utcnow().isoformat()
    units: List[MemoryUnit] = []

    for sheet in xls.sheet_names:
        df = pd.read_excel(path, sheet_name=sheet).fillna("")
        colmap = _resolve_columns(list(df.columns))
        if "question" not in colmap or "answer" not in colmap:
            continue  # sheet không có cột question/answer nhận diện được -> bỏ qua

        for row_index, row in df.iterrows():
            question = str(row[colmap["question"]]).strip()
            answer = str(row[colmap["answer"]]).strip()
            if not question or not answer:
                continue  # bỏ dòng thiếu question hoặc answer

            category = str(row[colmap["category"]]).strip() if "category" in colmap else ""

            content_lines = []
            if category:
                content_lines.append(f"Chủ đề: {category}")
            content_lines.append(f"Câu hỏi: {question}")
            content_lines.append(f"Trả lời: {answer}")
            content = normalize_text("\n".join(content_lines))

            # memory_id ổn định theo file + sheet + số dòng, không phụ thuộc nội dung.
            memory_id = stable_id(f"faq:{path.name}:{sheet}:{row_index}")

            units.append(
                MemoryUnit(
                    memory_id=memory_id,
                    content=content,
                    content_hash=content_hash(content),
                    memory_type="plaintext",
                    source_type="faq",
                    source_file=path.name,
                    source_path=str(path),
                    sheet_name=sheet,
                    row_index=int(row_index),
                    question=question,
                    answer=answer,
                    topic=infer_topic(category or question),
                    priority=1,  # FAQ ổn định, tần suất cao -> ưu tiên nhẹ hơn docx chunk
                    created_at=now,
                    updated_at=now,
                )
            )
    return units
