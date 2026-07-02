"""Smoke test thủ công cho MemOS-lite (mục 21 của tài liệu tuần 2).

Dùng FakeVectorStore + fake embedder (bag-of-words) thay cho Chroma/SentenceTransformer
thật, để chạy được ngay cả khi chưa cài các thư viện nặng đó. Interface (add/update/
delete/search) giống hệt VectorStore thật nên MemoryManager không cần biết sự khác biệt.
"""
from __future__ import annotations

import sys
import re
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from docx import Document as DocxDocument
import pandas as pd

from src.memory.manager import MemoryManager
from src.memory.lifecycle import refresh_lifecycle
from src.memory import dedup as dedup_module
from src.ingestion.docx_loader import build_memory_units_from_docx
from src.ingestion.faq_loader import build_memory_units_from_faq

TMP = ROOT / "tests" / "_tmp"


# ---------- fake embedder (bag-of-words hashing, đủ để test semantic-ish search) ----------
VOCAB_SIZE = 512


def fake_embed(texts):
    vectors = []
    for t in texts:
        vec = [0.0] * VOCAB_SIZE
        for word in re.findall(r"\w+", t.lower()):
            vec[hash(word) % VOCAB_SIZE] += 1.0
        vectors.append(vec)
    return vectors


class FakeVectorStore:
    """Cùng interface với src.retrieval.vector_store.VectorStore nhưng chạy in-memory."""

    def __init__(self, embedder):
        self._embedder = embedder
        self._store = {}  # memory_id -> (embedding, text, metadata)

    def add(self, memory_id, text, metadata):
        embedding = self._embedder([text])[0]
        self._store[memory_id] = (embedding, text, metadata)

    def update(self, memory_id, text, metadata):
        self.add(memory_id, text, metadata)

    def delete(self, memory_id):
        self._store.pop(memory_id, None)

    def search(self, query, top_k=10):
        q_emb = self._embedder([query])[0]
        scored = []
        for memory_id, (emb, _, _) in self._store.items():
            dot = sum(a * b for a, b in zip(q_emb, emb))
            na = sum(a * a for a in q_emb) ** 0.5
            nb = sum(b * b for b in emb) ** 0.5
            sim = dot / (na * nb) if na and nb else 0.0
            scored.append({"memory_id": memory_id, "distance": 1 - sim, "similarity": sim})
        scored.sort(key=lambda x: x["similarity"], reverse=True)
        return scored[:top_k]


def make_sample_docx(path: Path):
    doc = DocxDocument()
    doc.add_heading("Điều kiện vay tiền", level=1)
    doc.add_paragraph(
        "Khách hàng cần có tài khoản ViettelPay Pro đã xác thực và điểm tín dụng đủ điều kiện "
        "để đăng ký khoản vay tiền nhanh trên ứng dụng."
    )
    doc.add_heading("Điều kiện sử dụng bảo hiểm", level=1)
    doc.add_paragraph(
        "Khách hàng mua bảo hiểm cần cung cấp thông tin cá nhân chính xác và xác nhận điều "
        "khoản hợp đồng bảo hiểm trước khi thanh toán phí."
    )
    doc.save(str(path))


def make_sample_faq(path: Path):
    df = pd.DataFrame(
        {
            "Câu hỏi": ["Làm sao để nạp tiền điện thoại?", "Phí chuyển tiền liên ngân hàng là bao nhiêu?"],
            "Câu trả lời": [
                "Vào mục Nạp tiền, chọn nhà mạng và nhập số điện thoại cần nạp.",
                "Phí chuyển tiền liên ngân hàng là 0 đồng cho giao dịch dưới 500,000đ.",
            ],
            "Chủ đề": ["nap_tien", "chuyen_tien"],
        }
    )
    df.to_excel(path, sheet_name="FAQ", index=False)


def check(label, condition):
    status = "PASS" if condition else "FAIL"
    print(f"[{status}] {label}")
    assert condition, label


def main():
    if TMP.exists():
        shutil.rmtree(TMP)
    TMP.mkdir(parents=True)

    docx_path = TMP / "huong_dan_vay_bao_hiem.docx"
    faq_path = TMP / "faq.xlsx"
    make_sample_docx(docx_path)
    make_sample_faq(faq_path)

    db_path = str(TMP / "memories.db")
    manager = MemoryManager(db_path=db_path, chroma_path="", vector_store=FakeVectorStore(fake_embed))

    # ---------------- Test 1: Ingest DOCX ----------------
    docx_units = build_memory_units_from_docx(docx_path)
    check("Test1: tạo được memory từ docx", len(docx_units) >= 2)
    check("Test1: mỗi memory có source_file", all(u.source_file == docx_path.name for u in docx_units))
    check("Test1: có section_title", all(u.section_title for u in docx_units))
    check("Test1: có content_hash", all(u.content_hash for u in docx_units))

    summary_docx = manager.add_memories(docx_units)
    check("Test1: insert SQLite thành công", summary_docx["created"] == len(docx_units))
    check("Test1: có vector trong (fake) Chroma", len(manager.vector_store._store) == len(docx_units))

    # ---------------- Test 2: Ingest FAQ ----------------
    faq_units = build_memory_units_from_faq(faq_path)
    check("Test2: mỗi dòng FAQ hợp lệ tạo 1 memory", len(faq_units) == 2)
    check("Test2: memory có question/answer", all(u.question and u.answer for u in faq_units))
    check("Test2: source_type = faq", all(u.source_type == "faq" for u in faq_units))
    check("Test2: có row_index/sheet_name", all(u.sheet_name and u.row_index is not None for u in faq_units))

    summary_faq = manager.add_memories(faq_units)
    check("Test2: insert SQLite thành công", summary_faq["created"] == len(faq_units))

    # ---------------- Test 3: Duplicate hard (ingest lại) ----------------
    total_before = manager.conn.execute("SELECT COUNT(*) c FROM memories").fetchone()["c"]
    docx_units_again = build_memory_units_from_docx(docx_path)
    faq_units_again = build_memory_units_from_faq(faq_path)
    manager.add_memories(docx_units_again)
    manager.add_memories(faq_units_again)
    total_after = manager.conn.execute("SELECT COUNT(*) c FROM memories").fetchone()["c"]
    check("Test3: ingest lại không nhân đôi memory", total_before == total_after)

    # ---------------- Test 4: Find memory ----------------
    results = manager.find_memory("Điều kiện để vay tiền là gì?", top_k=3)
    check("Test4: query trả về kết quả liên quan", len(results) > 0)
    check("Test4: top-1 đúng về chủ đề vay tiền", results[0].topic == "vay_tien" or "vay" in results[0].content.lower())
    row = manager.conn.execute(
        "SELECT usage_count FROM memories WHERE memory_id = ?", (results[0].memory_id,)
    ).fetchone()
    check("Test4: usage_count tăng", row["usage_count"] >= 1)
    events = manager.conn.execute(
        "SELECT * FROM memory_events WHERE memory_id = ? AND event_type = 'retrieved'", (results[0].memory_id,)
    ).fetchall()
    check("Test4: event retrieved được ghi", len(events) >= 1)

    # ---------------- Test 5: Update memory ----------------
    target_id = docx_units[0].memory_id
    old_version = manager.get_memory(target_id).version
    manager.update_memory(target_id, "Nội dung MỚI: điều kiện vay đã thay đổi, cần thêm giấy tờ.", reason="test update")
    updated = manager.get_memory(target_id)
    check("Test5: version tăng", updated.version == old_version + 1)
    versions = manager.conn.execute(
        "SELECT * FROM memory_versions WHERE memory_id = ?", (target_id,)
    ).fetchall()
    check("Test5: bản cũ được lưu vào memory_versions", len(versions) >= 1)
    check("Test5: Chroma (fake) vector được cập nhật nội dung mới", manager.vector_store._store[target_id][1].startswith("Nội dung MỚI"))

    results_after_update = manager.find_memory("điều kiện vay đã thay đổi giấy tờ", top_k=3)
    check(
        "Test5: query sau update dùng nội dung mới",
        any("MỚI" in r.content for r in results_after_update),
    )

    # ---------------- Test 6: Expire memory ----------------
    expire_id = faq_units[0].memory_id
    manager.expire_memory(expire_id, reason="test expire")
    row = manager.conn.execute("SELECT status FROM memories WHERE memory_id = ?", (expire_id,)).fetchone()
    check("Test6: status chuyển thành expired", row["status"] == "expired")

    results_after_expire = manager.find_memory("Làm sao để nạp tiền điện thoại?", top_k=5)
    check(
        "Test6: memory expired không còn được retrieve",
        all(r.memory_id != expire_id for r in results_after_expire),
    )
    events = manager.conn.execute(
        "SELECT * FROM memory_events WHERE memory_id = ? AND event_type = 'expired'", (expire_id,)
    ).fetchall()
    check("Test6: event expired được ghi", len(events) >= 1)

    # ---------------- Bonus: lifecycle TTL ----------------
    ttl_id = faq_units[1].memory_id
    manager.conn.execute(
        "UPDATE memories SET ttl_until = '2000-01-01T00:00:00' WHERE memory_id = ?", (ttl_id,)
    )
    manager.conn.commit()
    summary = refresh_lifecycle(manager.conn)
    row = manager.conn.execute("SELECT status FROM memories WHERE memory_id = ?", (ttl_id,)).fetchone()
    check("Bonus: TTL quá hạn -> expired", row["status"] == "expired")
    check("Bonus: refresh_lifecycle đếm đúng số expired", summary["expired"] >= 1)

    # ---------------- Bonus: dedup + conflict report ----------------
    n_soft = dedup_module.find_soft_duplicates(manager.conn, fake_embed, threshold=0.99, report_path=str(TMP / "duplicates.csv"))
    n_conflict = dedup_module.detect_conflicts(manager.conn, report_path=str(TMP / "conflicts.csv"))
    check("Bonus: dedup report chạy không lỗi", (TMP / "duplicates.csv").exists())
    check("Bonus: conflict report chạy không lỗi", (TMP / "conflicts.csv").exists())

    print("\nTất cả smoke test PASS.")


if __name__ == "__main__":
    main()
