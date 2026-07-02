# MemOS-lite — Tuần 2

Triển khai theo "Tài liệu mô tả triển khai tuần 2": thêm lớp quản lý memory unit
(MemoryUnit / MemCube-lite) lên trên RAG baseline, với SQLite làm metadata store
và Chroma chỉ lưu embedding.

## Nhận xét ngắn về tài liệu tuần 2 (đã điều chỉnh khi code)

1. **Trùng trách nhiệm giữa `MemoryManager.find_memory` (11.3) và `Retriever` (13)** —
   cả hai đều mô tả search + scoring. Đã tách rõ: `Retriever.retrieve()` chỉ lo
   search Chroma + lọc/chấm điểm bằng SQLite (thuần, dễ test); `MemoryManager.find_memory()`
   gọi `Retriever` rồi mới lo phần side-effect (usage_count, last_used, ghi event).
2. **`memory_id` (10.1) nói sinh từ "source + section/row + content hash"**, nhưng mục
   11.4 lại yêu cầu update giữ nguyên `memory_id` và tăng `version` khi content đổi.
   Hai yêu cầu này mâu thuẫn nếu hash nằm trong id. Đã chọn: `memory_id` sinh ổn định
   từ **vị trí** (file + section/row), không phụ thuộc nội dung; `content_hash` là field
   riêng dùng để dedup. Nhờ vậy update giữ nguyên id, ingest lại vẫn dedup đúng.
3. Mục 5 (cấu trúc thư mục) không có file riêng cho "topic inference" (8.5) hay
   "conflict detection" (18) — đã gộp topic inference vào `ingestion/cleaner.py` và
   conflict detection vào `memory/dedup.py` cho gọn, thay vì phát sinh thêm module.
4. Còn lại tài liệu khá đầy đủ và bám sát problem statement (ingest có cấu trúc,
   lifecycle active/cold/expired, TTL, provenance, dedup cứng/mềm, so sánh với RAG
   baseline). Đã giữ nguyên phần lớn thiết kế DB (3 bảng) và pipeline như mô tả.

## Cấu trúc

```
src/
  config.py, embeddings.py        # tái dùng gần như nguyên baseline
  memory/
    schema.py      # MemoryUnit, MemoryUnitResult, status/event constants
    db.py           # SQLite: 3 bảng memories / memory_versions / memory_events
    manager.py      # MemoryManager: add / find / update / expire / mark_cold / promote_hot
    lifecycle.py    # refresh_lifecycle(): TTL -> expired, inactive -> cold
    dedup.py        # dedup mềm (cosine) + phát hiện conflict, chỉ report ra CSV
  ingestion/
    cleaner.py      # normalize text, content_hash, infer_topic (rule-based)
    chunker.py       # chunk theo section, ưu tiên cắt tại câu/dòng
    docx_loader.py   # DOCX -> section theo heading -> chunk -> MemoryUnit
    faq_loader.py     # FAQ XLSX -> mapping cột linh hoạt -> MemoryUnit / dòng
  retrieval/
    vector_store.py  # wrapper mỏng quanh Chroma (chỉ lưu embedding + id + metadata nhẹ)
    retriever.py      # search Chroma + lọc/chấm điểm bằng SQLite (loại expired, ưu tiên FAQ)
  qa/
    prompt_builder.py # build prompt có nguồn rõ ràng từ MemoryUnitResult
    answerer.py        # gọi Ollama + gắn "Nguồn tham khảo" vào cuối câu trả lời

scripts/
  ingest_memories.py     # ingest DOCX + FAQ -> MemoryUnit, in summary
  run_retrieval_eval.py  # eval retrieval qua MemoryManager (thay vì Chroma trực tiếp)
  refresh_lifecycle.py   # chạy TTL/cold rule thủ công (nên đặt cron)

chat_cli.py, app_streamlit.py   # đã refactor: dùng MemoryManager thay vì store.search cũ

tests/
  manual_smoke_test.py   # test thủ công cho 6 case ở mục 21, chạy bằng fake vector
                          # store nên KHÔNG cần cài chromadb/sentence-transformers
```

## Chạy thử (không cần cài gì thêm)

```bash
python3 tests/manual_smoke_test.py
```

Test này dựng file DOCX/FAQ mẫu, dùng embedder giả (bag-of-words) thay Chroma/SBERT
thật để kiểm tra toàn bộ logic: ingest, dedup cứng, find, update (version tăng +
lưu bản cũ), expire, TTL, report dedup mềm/conflict.

## Chạy thật (cần cài đủ dependencies)

```bash
pip install -r requirements.txt --break-system-packages

# đặt file .docx vào data/raw/docs/, file FAQ .xlsx vào data/raw/faq/
python3 scripts/ingest_memories.py --reset

python3 chat_cli.py
# hoặc: streamlit run app_streamlit.py

python3 scripts/refresh_lifecycle.py       # chạy định kỳ để cập nhật TTL/cold
python3 scripts/run_retrieval_eval.py --eval-file data/eval/questions.csv
```

## Lưu ý

- Code baseline cũ (`ingest.py`, `store.py`, `chunking.py`, `loaders.py`) được giữ
  nguyên, không xoá — theo đúng yêu cầu mục 5/23.1 của tài liệu.
- Chưa triển khai (đúng phạm vi ngoài tuần 2): KV-cache thật, LoRA/fine-tuning,
  graph memory, phân quyền đầy đủ, cá nhân hoá đa người dùng, cloud deployment.
