from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.embeddings import embed_texts
from src.memory.lifecycle import refresh_lifecycle
from src.memory.manager import MemoryManager


def main():
    parser = argparse.ArgumentParser(description="Quét TTL/cold rule và cập nhật status memory")
    parser.add_argument("--db", default="storage/memories.db")
    parser.add_argument("--chroma", default="storage/chroma")
    parser.add_argument("--cold-after-days", type=int, default=60)
    parser.add_argument("--cold-usage-threshold", type=int, default=2)
    args = parser.parse_args()

    manager = MemoryManager(db_path=args.db, chroma_path=args.chroma, embedder=embed_texts)
    summary = refresh_lifecycle(manager.conn, args.cold_after_days, args.cold_usage_threshold)
    print(f"Expired: {summary['expired']}, Marked cold: {summary['marked_cold']}")


if __name__ == "__main__":
    main()
