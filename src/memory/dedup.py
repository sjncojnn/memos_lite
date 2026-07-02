from __future__ import annotations

import csv
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import Callable, List

from . import db as db_module
from .schema import EVENT_CONFLICT


def _cosine(a: List[float], b: List[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    norm_a = sum(x * x for x in a) ** 0.5
    norm_b = sum(y * y for y in b) ** 0.5
    if norm_a == 0 or norm_b == 0:
        return 0.0
    return dot / (norm_a * norm_b)


def find_soft_duplicates(
    conn: sqlite3.Connection,
    embedder: Callable[[List[str]], List[List[float]]],
    threshold: float = 0.92,
    report_path: str = "reports/duplicates.csv",
) -> int:
    """So khớp mềm bằng cosine similarity giữa các memory (mục 17.2).

    Chỉ ghi report, KHÔNG tự động xoá memory nào.
    """
    rows = db_module.list_active(conn)
    if len(rows) < 2:
        Path(report_path).parent.mkdir(parents=True, exist_ok=True)
        Path(report_path).write_text("memory_id_a,memory_id_b,similarity\n", encoding="utf-8")
        return 0

    embeddings = embedder([r["content"] for r in rows])

    pairs = []
    for i in range(len(rows)):
        for j in range(i + 1, len(rows)):
            sim = _cosine(embeddings[i], embeddings[j])
            if sim >= threshold:
                pairs.append((rows[i]["memory_id"], rows[j]["memory_id"], round(sim, 4)))

    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["memory_id_a", "memory_id_b", "similarity"])
        writer.writerows(pairs)
    return len(pairs)


def detect_conflicts(conn: sqlite3.Connection, report_path: str = "reports/conflicts.csv") -> int:
    """Phát hiện xung đột đơn giản, chỉ report (mục 18):

    - FAQ: câu hỏi giống nhau nhưng câu trả lời khác nhau.
    - DOCX: cùng topic + section_title nhưng nội dung khác nhau nhiều (overlap từ vựng thấp).
    """
    rows = db_module.list_active(conn)
    conflicts = []
    now = datetime.utcnow().isoformat()

    faq_by_question: dict = {}
    docx_by_group: dict = {}

    for r in rows:
        if r["source_type"] == "faq" and r["question"]:
            faq_by_question.setdefault(r["question"].strip().lower(), []).append(r)
        elif r["source_type"] == "docx":
            docx_by_group.setdefault((r["topic"], r["section_title"]), []).append(r)

    for question, group in faq_by_question.items():
        answers = {g["answer"].strip().lower() for g in group}
        if len(group) >= 2 and len(answers) > 1:
            for g in group:
                conflicts.append((g["memory_id"], "faq_answer_mismatch", question))
                db_module.insert_event(conn, g["memory_id"], EVENT_CONFLICT, now, question)

    for (topic, section), group in docx_by_group.items():
        if len(group) < 2:
            continue
        word_sets = [set(g["content"].lower().split()) for g in group]
        for i in range(len(group)):
            for j in range(i + 1, len(group)):
                union = word_sets[i] | word_sets[j]
                overlap = len(word_sets[i] & word_sets[j]) / max(1, len(union))
                if overlap < 0.3:
                    detail = f"{topic}/{section}"
                    conflicts.append((group[i]["memory_id"], "docx_content_diverge", detail))
                    db_module.insert_event(conn, group[i]["memory_id"], EVENT_CONFLICT, now, detail)

    Path(report_path).parent.mkdir(parents=True, exist_ok=True)
    with open(report_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["memory_id", "conflict_type", "detail"])
        writer.writerows(conflicts)
    return len(conflicts)
