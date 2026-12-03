"""Download the book if needed and build the Chroma vector index (run once)."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.download_book import main as download_book  # noqa: E402
from src.config import BOOK_DIR  # noqa: E402
from src.rag import build_index  # noqa: E402

if __name__ == "__main__":
    if not list(BOOK_DIR.glob("*.md")):
        download_book()
    print(f"Index built with {build_index()} chunks.")
