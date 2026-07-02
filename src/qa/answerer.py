from __future__ import annotations

from typing import List

import requests

from ..config import OLLAMA_BASE_URL, OLLAMA_MODEL
from ..memory.schema import MemoryUnitResult
from .prompt_builder import build_prompt, source_label


def _call_ollama(prompt: str) -> str:
    url = f"{OLLAMA_BASE_URL}/api/generate"
    payload = {
        "model": OLLAMA_MODEL,
        "prompt": prompt,
        "stream": False,
        "options": {"temperature": 0.1, "top_p": 0.9},
    }
    try:
        response = requests.post(url, json=payload, timeout=180)
        response.raise_for_status()
    except requests.RequestException as exc:
        raise RuntimeError(
            "Không gọi được Ollama. Hãy mở Ollama app hoặc chạy `ollama serve`, "
            f"và kiểm tra model `{OLLAMA_MODEL}` đã được pull chưa. Lỗi: {exc}"
        ) from exc
    return response.json().get("response", "").strip()


def format_sources(results: List[MemoryUnitResult], dev_mode: bool = False) -> str:
    lines = []
    for r in results:
        line = f"- {source_label(r)}"
        if dev_mode:
            line += f" (memory_id={r.memory_id}, score={r.score})"
        lines.append(line)
    return "\n".join(lines)


def generate_answer(question: str, results: List[MemoryUnitResult], dev_mode: bool = False) -> str:
    """Câu trả lời cuối cùng luôn có 2 phần: trả lời + nguồn tham khảo (mục 15)."""
    if not results:
        return "Tôi chưa tìm thấy thông tin đủ chắc trong tài liệu."

    prompt = build_prompt(question, results)
    answer = _call_ollama(prompt)
    sources = format_sources(results, dev_mode=dev_mode)
    return f"{answer}\n\nNguồn tham khảo:\n{sources}"
