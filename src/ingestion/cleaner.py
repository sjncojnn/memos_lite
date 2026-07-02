from __future__ import annotations

import hashlib
import re

# Keyword -> topic, xét theo thứ tự (mục 8.5). Không match -> "unknown".
TOPIC_RULES = [
    (["vay", "khoản vay", "khoan vay"], "vay_tien"),
    (["bảo hiểm", "bao hiem"], "bao_hiem"),
    (["chuyển tiền", "chuyen tien"], "chuyen_tien"),
    (["nạp tiền", "nap tien"], "nap_tien"),
    (["hóa đơn", "hoa don"], "hoa_don"),
    (["điện", "nước", "dien", "nuoc"], "thanh_toan_hoa_don"),
    (["tài khoản", "mật khẩu", "tai khoan", "mat khau"], "tai_khoan"),
    (["bhxh"], "bhxh"),
]


def normalize_text(text: str) -> str:
    """Chuẩn hoá nhẹ để hiển thị/lưu content: bỏ dòng trắng, trim khoảng trắng."""
    lines = [line.strip() for line in text.replace("\r", "\n").split("\n")]
    lines = [line for line in lines if line]
    return "\n".join(lines)


def normalize_for_hash(text: str) -> str:
    """Chuẩn hoá mạnh tay hơn để hash/so trùng (mục 10.2): lowercase, gộp khoảng trắng."""
    text = text.lower().strip()
    text = re.sub(r"\s+", " ", text)
    return text


def content_hash(text: str) -> str:
    return hashlib.sha256(normalize_for_hash(text).encode("utf-8", errors="ignore")).hexdigest()


def stable_id(text: str) -> str:
    """ID ổn định 24 ký tự, dùng cho memory_id (không phụ thuộc content, xem docx_loader/faq_loader)."""
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:24]


def infer_topic(text: str) -> str:
    lowered = text.lower()
    for keywords, topic in TOPIC_RULES:
        if any(kw in lowered for kw in keywords):
            return topic
    return "unknown"
