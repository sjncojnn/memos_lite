from __future__ import annotations

from typing import List

from ..memory.schema import MemoryUnitResult

SYSTEM_PROMPT = """Bạn là trợ lý hỏi đáp nghiệp vụ.
Chỉ trả lời dựa trên MEMORY CONTEXT được cung cấp bên dưới.
Nếu memory context không đủ thông tin, hãy nói rõ: "Tôi chưa tìm thấy thông tin đủ chắc trong tài liệu.".
Không bịa quy trình, phí, điều kiện, thời hạn, hoặc chính sách.
"""


def source_label(r: MemoryUnitResult) -> str:
    if r.source_type == "faq":
        return f"{r.source_file} / Sheet: {r.sheet_name} / Row: {r.row_index}"
    if r.section_title:
        return f"{r.source_file} / Section: {r.section_title}"
    return r.source_file


def build_context_block(results: List[MemoryUnitResult]) -> str:
    blocks = []
    for i, r in enumerate(results, start=1):
        blocks.append(
            f"[Memory {i}]\n"
            f"Memory ID: {r.memory_id}\n"
            f"Source: {source_label(r)}\n"
            f"Topic: {r.topic}\n"
            f"Content:\n{r.content}"
        )
    return "\n\n".join(blocks)


def build_prompt(question: str, results: List[MemoryUnitResult]) -> str:
    context = build_context_block(results)
    return f"""{SYSTEM_PROMPT}

MEMORY CONTEXT:
{context}

CÂU HỎI:
{question}

TRẢ LỜI BẰNG TIẾNG VIỆT:
"""
