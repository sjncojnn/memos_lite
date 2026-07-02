import os

from dotenv import load_dotenv

load_dotenv()

OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "llama3.2:3b")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434")
EMBEDDING_MODEL = os.getenv(
    "EMBEDDING_MODEL", "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
)

# Chroma (vector) + SQLite (metadata) - hai kho lưu trữ song song, xem nguyên tắc 3
CHROMA_PATH = os.getenv("CHROMA_PATH", "storage/chroma")
COLLECTION_NAME = os.getenv("COLLECTION_NAME", "memos_lite")
DB_PATH = os.getenv("DB_PATH", "storage/memories.db")

# Lifecycle defaults (mục 16.3)
DEFAULT_COLD_AFTER_DAYS = int(os.getenv("COLD_AFTER_DAYS", "60"))
DEFAULT_COLD_USAGE_THRESHOLD = int(os.getenv("COLD_USAGE_THRESHOLD", "2"))

# Dedup mềm (mục 17.2)
SOFT_DUP_THRESHOLD = float(os.getenv("SOFT_DUP_THRESHOLD", "0.92"))
