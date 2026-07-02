from __future__ import annotations

from typing import List


def chunk_section(text: str, chunk_size: int = 700, overlap: int = 100) -> List[str]:
    """Chunk một section thành các đoạn vừa phải.

    chunk_size/overlap tính theo ký tự (ước lượng thô cho token khi chưa có tokenizer
    chính xác - xem mục 8.4). Ưu tiên cắt tại xuống dòng hoặc cuối câu.
    """
    text = text.strip()
    if not text:
        return []
    if len(text) <= chunk_size:
        return [text]

    chunks = []
    start = 0
    n = len(text)
    while start < n:
        end = min(start + chunk_size, n)
        raw = text[start:end]

        if end < n:
            cut_candidates = [raw.rfind("\n"), raw.rfind(". "), raw.rfind("? "), raw.rfind("! ")]
            cut = max(cut_candidates)
            if cut > chunk_size * 0.55:
                end = start + cut + 1
                raw = text[start:end]

        chunk = raw.strip()
        if chunk:
            chunks.append(chunk)

        if end >= n:
            break
        start = max(0, end - overlap)

    return chunks
