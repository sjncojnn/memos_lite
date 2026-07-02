from __future__ import annotations

import time

from src.embeddings import embed_texts
from src.memory.manager import MemoryManager
from src.qa.answerer import generate_answer

DB_PATH = "storage/memories.db"
CHROMA_PATH = "storage/chroma"


def main():
    print("MemOS-lite RAG CLI. Gõ 'exit' để thoát.")
    manager = MemoryManager(db_path=DB_PATH, chroma_path=CHROMA_PATH, embedder=embed_texts)

    while True:
        question = input("\nBạn hỏi: ").strip()
        if question.lower() in {"exit", "quit", "q"}:
            break
        if not question:
            continue

        start = time.perf_counter()
        results = manager.find_memory(question, top_k=5)
        answer = generate_answer(question, results, dev_mode=True)
        elapsed = time.perf_counter() - start

        print("\n--- Trả lời ---")
        print(answer)
        print(f"\nLatency: {elapsed:.2f}s")


if __name__ == "__main__":
    main()
