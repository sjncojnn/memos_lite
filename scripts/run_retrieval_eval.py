from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pandas as pd

from src.embeddings import embed_texts
from src.memory.manager import MemoryManager


def main():
    parser = argparse.ArgumentParser(description="Đánh giá retrieval qua MemoryManager.find_memory")
    parser.add_argument("--eval-file", default="data/eval/questions.csv")
    parser.add_argument("--db", default="storage/memories.db")
    parser.add_argument("--chroma", default="storage/chroma")
    parser.add_argument("--top-k", type=int, default=5)
    parser.add_argument("--output", default="reports/retrieval_eval.csv")
    args = parser.parse_args()

    manager = MemoryManager(db_path=args.db, chroma_path=args.chroma, embedder=embed_texts)
    df = pd.read_csv(args.eval_file).fillna("")

    rows = []
    for _, row in df.iterrows():
        question = str(row["question"]).strip()
        expected = str(row["expected_source"]).strip().lower()
        results = manager.find_memory(question, top_k=args.top_k)
        sources = [r.source_file for r in results]
        source_text = " | ".join(sources).lower()
        hit = bool(expected and expected in source_text)
        rows.append(
            {
                "question": question,
                "expected_source": expected,
                "hit_at_k": int(hit),
                "retrieved_sources": " | ".join(sources),
            }
        )

    out = pd.DataFrame(rows)
    Path(args.output).parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(args.output, index=False)
    print(f"Hit@{args.top_k}: {out['hit_at_k'].mean():.3f} ({out['hit_at_k'].sum()}/{len(out)})")
    print(f"Saved: {args.output}")


if __name__ == "__main__":
    main()
