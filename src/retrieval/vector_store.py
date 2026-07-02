from __future__ import annotations

from typing import Callable, Dict, List, Optional


class VectorStore:
    """Wrapper mỏng quanh Chroma.

    Chroma CHỈ lưu embedding, memory_id và vài field metadata nhẹ để lọc nhanh
    (mục 12.2). SQLite mới là source of truth cho toàn bộ metadata.

    `chromadb` được import trễ (bên trong __init__) để phần còn lại của package
    vẫn import/test được ngay cả khi chưa cài chromadb trong môi trường hiện tại.
    """

    def __init__(
        self,
        chroma_path: str,
        collection_name: str = "memos_lite",
        embedder: Optional[Callable[[List[str]], List[List[float]]]] = None,
    ):
        import chromadb
        from chromadb.config import Settings

        client = chromadb.PersistentClient(path=chroma_path, settings=Settings(anonymized_telemetry=False))
        self.collection = client.get_or_create_collection(
            name=collection_name, metadata={"hnsw:space": "cosine"}
        )
        self._embedder = embedder

    def _embed(self, texts: List[str]) -> List[List[float]]:
        if self._embedder is None:
            from ..embeddings import embed_texts

            self._embedder = embed_texts
        return self._embedder(texts)

    def add(self, memory_id: str, text: str, metadata: Dict) -> None:
        embedding = self._embed([text])[0]
        self.collection.upsert(ids=[memory_id], documents=[text], embeddings=[embedding], metadatas=[metadata])

    def update(self, memory_id: str, text: str, metadata: Dict) -> None:
        self.add(memory_id, text, metadata)  # upsert theo memory_id = add hoặc replace

    def delete(self, memory_id: str) -> None:
        try:
            self.collection.delete(ids=[memory_id])
        except Exception:
            pass

    def search(self, query: str, top_k: int = 10) -> List[Dict]:
        embedding = self._embed([query])[0]
        result = self.collection.query(query_embeddings=[embedding], n_results=top_k, include=["distances"])
        if not result["ids"] or not result["ids"][0]:
            return []
        hits = []
        for memory_id, distance in zip(result["ids"][0], result["distances"][0]):
            hits.append({"memory_id": memory_id, "distance": distance, "similarity": 1 - distance})
        return hits
