"""
RAG retriever for F1 knowledge base.
Uses ChromaDB for similarity search on Wikipedia content.
"""
import os
from functools import lru_cache

from langchain_chroma import Chroma
from langchain_community.embeddings import HuggingFaceEmbeddings
from langchain_core.tools import tool

CHROMA_DIR = os.environ.get("CHROMA_PERSIST_DIR", "./chroma_db")
COLLECTION = os.environ.get("CHROMA_COLLECTION", "f1_knowledge")
EMBEDDING_MODEL = "all-MiniLM-L6-v2"

@lru_cache(maxsize=1)
def _get_vectorstore() -> Chroma:
    embeddings = HuggingFaceEmbeddings(model_name=EMBEDDING_MODEL)
    return Chroma(
        persist_directory=CHROMA_DIR,
        collection_name=COLLECTION,
        embedding_function=embeddings,
    )

@tool
def search_f1_knowledge(query: str, k: int = 5) -> str:
    """
    Search the F1 knowledge base sourced from Wikipedia.
    Covers F1 rules, regulations, penalties, race procedures, car technology,
    sport history, championship records, and race format.
    Returns the most relevant excerpts with their source article and section.
    """
    vs = _get_vectorstore()
    docs = vs.similarity_search(query, k=k)
    results = []
    for i, doc in enumerate(docs, 1):
        source = doc.metadata.get("source", "unknown")
        title = doc.metadata.get("title", source)
        section = doc.metadata.get("h2") or doc.metadata.get("h1") or ""
        header = f"[{i}] {title}" + (f" › {section}" if section else "")
        results.append(f"{header}\n{doc.page_content}")
    return "\n\n---\n\n".join(results)
