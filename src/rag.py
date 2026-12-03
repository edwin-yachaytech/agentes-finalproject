"""Retrieval-augmented generation over the book and the course notes (R12).

Both sources live in one Chroma collection; a metadata filter turns it into two
retrievers so that the explain chain can query them in parallel (R4).
"""
from functools import lru_cache

from langchain_core.documents import Document

from .config import (BOOK_DIR, CHROMA_DIR, EMBED_MODEL, NOTES_DIR, OLLAMA_URL, TOP_K_BOOK,
                     TOP_K_NOTES)

COLLECTION = "pytutor"


def _embeddings():
    from langchain_ollama import OllamaEmbeddings
    return OllamaEmbeddings(model=EMBED_MODEL, base_url=OLLAMA_URL)


def load_documents() -> list[Document]:
    docs = []
    for folder, source_type in ((BOOK_DIR, "book"), (NOTES_DIR, "notes")):
        for path in sorted(folder.glob("*.md")):
            docs.append(Document(page_content=path.read_text(encoding="utf-8"),
                                 metadata={"source_type": source_type, "file": path.name}))
    return docs


def build_index() -> int:
    """Split the Markdown files and (re)build the Chroma index. Returns #chunks."""
    import shutil

    from langchain_chroma import Chroma
    from langchain_text_splitters import RecursiveCharacterTextSplitter

    docs = load_documents()
    if not docs:
        raise SystemExit("No documents found. Run: python scripts/download_book.py")
    splitter = RecursiveCharacterTextSplitter(chunk_size=1200, chunk_overlap=150,
                                              separators=["\n## ", "\n### ", "\n\n", "\n", " "])
    chunks = splitter.split_documents(docs)
    shutil.rmtree(CHROMA_DIR, ignore_errors=True)
    Chroma.from_documents(chunks, _embeddings(), collection_name=COLLECTION,
                          persist_directory=str(CHROMA_DIR))
    return len(chunks)


@lru_cache(maxsize=1)
def get_retrievers():
    """Return (book_retriever, notes_retriever)."""
    from langchain_chroma import Chroma

    store = Chroma(collection_name=COLLECTION, embedding_function=_embeddings(),
                   persist_directory=str(CHROMA_DIR))
    book = store.as_retriever(search_kwargs={"k": TOP_K_BOOK, "filter": {"source_type": "book"}})
    notes = store.as_retriever(search_kwargs={"k": TOP_K_NOTES, "filter": {"source_type": "notes"}})
    return book, notes


def format_docs(docs: list[Document]) -> str:
    if not docs:
        return "(no relevant material found)"
    return "\n---\n".join(f"[{d.metadata.get('file', '?')}] {d.page_content[:1000]}" for d in docs)
