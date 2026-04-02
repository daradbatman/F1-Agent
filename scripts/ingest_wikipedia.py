"""
Step 2 of the RAG pipeline.
Reads .md files from data/wikipedia/, chunks them, and embeds into ChromaDB.

Run: uv run python -m scripts.ingest_wikipedia
Re-run whenever fetch_wikipedia.py has been run to pull updated articles.
"""
from __future__ import annotations

import os
from pathlib import Path

from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter
from langchain_chroma import Chroma
from langchain_community.document_loaders import UnstructuredMarkdownLoader
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.documents import Document

WIKI_DIR = Path("data/wikipedia")
CHROMA_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_db")
COLLECTION = os.environ.get("CHROMA_COLLECTION", "f1_knowledge")
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

# Chunk sizes tuned for Wikipedia prose
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100

# Split on Markdown headings first to keep sections coherent,
# then fall back to character splitting for oversized sections.
HEADER_SPLITS = [
    ("#",  "h1"),
    ("##", "h2"),
    ("###","h3"),
]


def load_markdown_files() -> list[Document]:
    md_files = sorted(WIKI_DIR.glob("*.md"))
    if not md_files:
        raise FileNotFoundError(
            f"No .md files found in {WIKI_DIR}. "
            "Run `uv run python -m scripts.fetch_wikipedia` first."
        )
    print(f"  Found {len(md_files)} Markdown files.")
    docs: list[Document] = []
    for path in md_files:
        loader = UnstructuredMarkdownLoader(str(path), mode="elements")
        loaded = loader.load()
        # Attach the source filename as metadata on every element
        for doc in loaded:
            doc.metadata.setdefault("source", path.name)
            doc.metadata.setdefault("title", path.stem.replace("_", " ").title())
        docs.extend(loaded)
    print(f"  Loaded {len(docs)} document elements.")
    return docs


def chunk_documents(docs: list[Document]) -> list[Document]:
    # Header-aware splitter keeps heading context in each chunk
    header_splitter = MarkdownHeaderTextSplitter(
        headers_to_split_on=HEADER_SPLITS,
        strip_headers=False,
    )
    # Character splitter for anything still too large after header splitting
    char_splitter = RecursiveCharacterTextSplitter(
        chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP,
        separators=["\n\n", "\n", ". ", " "],
    )

    chunks: list[Document] = []
    for doc in docs:
        # Header split (works on raw markdown text)
        header_chunks = header_splitter.split_text(doc.page_content)
        for hc in header_chunks:
            # Carry over parent metadata, merge header metadata
            merged_meta = {**doc.metadata, **hc.metadata}
            child = Document(page_content=hc.page_content, metadata=merged_meta)
            # Character split within each header section
            sub_chunks = char_splitter.split_documents([child])
            chunks.extend(sub_chunks)

    print(f"  Produced {len(chunks)} chunks.")
    return chunks


def ingest():
    print("Loading Markdown files...")
    docs = load_markdown_files()

    print("Chunking...")
    chunks = chunk_documents(docs)

    print("Loading embedding model (downloads ~80 MB on first run)...")
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)

    print(f"Embedding and storing in ChromaDB at '{CHROMA_DIR}' / collection '{COLLECTION}'...")
    # Wipe and recreate the collection so re-runs don't duplicate chunks
    vectorstore = Chroma.from_documents(
        documents=chunks,
        embedding=embeddings,
        persist_directory=CHROMA_DIR,
        collection_name=COLLECTION,
        collection_metadata={"hnsw:space": "cosine"},
    )
    print(f"  ✅ Stored {len(chunks)} chunks.")
    return vectorstore


if __name__ == "__main__":
    ingest()
    print("\nIngestion complete. You can now start the API server.")
