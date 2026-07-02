from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.embeddings import embed_texts
from src.ingestion.docx_loader import build_memory_units_from_docx
from src.ingestion.faq_loader import build_memory_units_from_faq
from src.memory import dedup as dedup_module
from src.memory.manager import MemoryManager


def main():
    parser = argparse.ArgumentParser(description="Ingest DOCX + FAQ thành MemoryUnit (MemOS-lite)")
    parser.add_argument("--docs", default="data/raw/docs", help="Thư mục chứa file .docx")
    parser.add_argument("--faq", default="data/raw/faq", help="Thư mục chứa file FAQ .xlsx")
    parser.add_argument("--db", default="storage/memories.db")
    parser.add_argument("--chroma", default="storage/chroma")
    parser.add_argument("--reset", action="store_true", help="Xoá storage cũ và ingest lại từ đầu")
    args = parser.parse_args()

    if args.reset:
        Path(args.db).unlink(missing_ok=True)
        shutil.rmtree(args.chroma, ignore_errors=True)

    manager = MemoryManager(db_path=args.db, chroma_path=args.chroma, embedder=embed_texts)

    docx_files = sorted(Path(args.docs).rglob("*.docx")) if Path(args.docs).exists() else []
    faq_files = sorted(Path(args.faq).rglob("*.xlsx")) if Path(args.faq).exists() else []

    total_faq_rows = 0
    created, duplicates, failed = 0, 0, 0

    for path in docx_files:
        units = build_memory_units_from_docx(path)
        summary = manager.add_memories(units)
        created += summary["created"]
        duplicates += summary["duplicates"]
        failed += summary["failed"]

    for path in faq_files:
        units = build_memory_units_from_faq(path)
        total_faq_rows += len(units)
        summary = manager.add_memories(units)
        created += summary["created"]
        duplicates += summary["duplicates"]
        failed += summary["failed"]

    n_soft_dupes = dedup_module.find_soft_duplicates(manager.conn, embed_texts)
    n_conflicts = dedup_module.detect_conflicts(manager.conn)

    active_total = manager.conn.execute(
        "SELECT COUNT(*) c FROM memories WHERE status = 'active'"
    ).fetchone()["c"]

    print("=== Ingest summary ===")
    print(f"Total DOCX files processed: {len(docx_files)}")
    print(f"Total FAQ rows processed: {total_faq_rows}")
    print(f"Total memory units created: {created}")
    print(f"Total duplicates skipped: {duplicates}")
    print(f"Total active memories: {active_total}")
    print(f"Total failed rows/files: {failed}")
    print(f"Soft-duplicate pairs found: {n_soft_dupes} (reports/duplicates.csv)")
    print(f"Possible conflicts found: {n_conflicts} (reports/conflicts.csv)")
    print(f"SQLite DB: {args.db}")
    print(f"Chroma store: {args.chroma}")


if __name__ == "__main__":
    main()
