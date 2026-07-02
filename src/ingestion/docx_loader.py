from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import List

from docx import Document

from ..memory.schema import MemoryUnit
from .chunker import chunk_section
from .cleaner import content_hash, infer_topic, normalize_text, stable_id


def _is_heading(paragraph) -> bool:
    style_name = (paragraph.style.name if paragraph.style else "") or ""
    style_name = style_name.lower()
    return style_name.startswith("heading") or style_name == "title"


def parse_docx_sections(path: Path) -> List[dict]:
    """Đọc docx, gom paragraph/table theo heading gần nhất.

    Trả về list[{"section_title": str, "text": str}]. Nếu docx không có heading nào,
    toàn bộ nội dung nằm trong một section mặc định.
    """
    doc = Document(str(path))
    sections: List[dict] = []
    current_title = "Tổng quan"
    current_lines: List[str] = []

    def flush():
        text = normalize_text("\n".join(current_lines))
        if text:
            sections.append({"section_title": current_title, "text": text})

    for para in doc.paragraphs:
        txt = para.text.strip()
        if not txt:
            continue
        if _is_heading(para):
            flush()
            current_title = txt
            current_lines = []
        else:
            current_lines.append(txt)

    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip().replace("\n", " ") for c in row.cells]
            row_text = " | ".join([c for c in cells if c])
            if row_text:
                current_lines.append(row_text)

    flush()
    return sections


def build_memory_units_from_docx(
    path: Path, chunk_size: int = 700, overlap: int = 100
) -> List[MemoryUnit]:
    """Pipeline mục 8.3: đọc -> gom section -> chunk -> tạo MemoryUnit tự động."""
    path = Path(path)
    sections = parse_docx_sections(path)
    now = datetime.utcnow().isoformat()
    units: List[MemoryUnit] = []

    for section in sections:
        chunks = chunk_section(section["text"], chunk_size=chunk_size, overlap=overlap)
        for idx, chunk in enumerate(chunks):
            # Format nội dung có kèm section title để LLM hiểu ngữ cảnh (mục 8.6).
            display_content = f"[Section: {section['section_title']}]\n{chunk}"

            # memory_id ổn định theo VỊ TRÍ (file + section + thứ tự chunk), không phụ
            # thuộc nội dung -> khi update_memory đổi content, memory_id vẫn giữ nguyên.
            memory_id = stable_id(f"docx:{path.name}:{section['section_title']}:{idx}")

            units.append(
                MemoryUnit(
                    memory_id=memory_id,
                    content=display_content,
                    content_hash=content_hash(display_content),
                    memory_type="plaintext",
                    source_type="docx",
                    source_file=path.name,
                    source_path=str(path),
                    section_title=section["section_title"],
                    topic=infer_topic(section["section_title"] + " " + chunk),
                    created_at=now,
                    updated_at=now,
                )
            )
    return units
