from __future__ import annotations

import time

import streamlit as st

from src.embeddings import embed_texts
from src.memory.manager import MemoryManager
from src.qa.answerer import generate_answer

st.set_page_config(page_title="MemOS-lite RAG", layout="wide")
st.title("MemOS-lite RAG")
st.caption("RAG có quản lý memory unit: SQLite metadata + Chroma vector + lifecycle.")


@st.cache_resource
def get_manager() -> MemoryManager:
    return MemoryManager(db_path="storage/memories.db", chroma_path="storage/chroma", embedder=embed_texts)


manager = get_manager()

top_k = st.sidebar.slider("Top-k memory", 1, 10, 5)
dev_mode = st.sidebar.checkbox("Dev mode (hiện memory_id)", value=False)
question = st.text_area("Câu hỏi", placeholder="Nhập câu hỏi nghiệp vụ...")

if st.button("Hỏi", type="primary") and question.strip():
    start = time.perf_counter()
    results = manager.find_memory(question.strip(), top_k=top_k)
    answer = generate_answer(question.strip(), results, dev_mode=dev_mode)
    elapsed = time.perf_counter() - start

    st.subheader("Trả lời")
    st.write(answer)
    st.caption(f"Latency: {elapsed:.2f}s")

    st.subheader("Memory được truy hồi")
    for i, r in enumerate(results, 1):
        with st.expander(f"{i}. {r.source_file} | score={r.score} | status={r.status}"):
            st.write(r.content)
            st.json(r.__dict__)
