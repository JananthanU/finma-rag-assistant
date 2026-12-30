"""Suche. Alles ausserhalb dieser Datei kennt nur die Schnittstelle `Retriever`.

Deshalb lässt sich Chroma in Version 2 durch Azure AI Search ersetzen.
"""

from pathlib import Path
from typing import Protocol

from langchain_chroma import Chroma
from langchain_core.embeddings import Embeddings

from src.config import get_settings
from src.models import Chunk, Hit, IndexNotReadyError


def searchable_text(chunk: Chunk) -> str:
    """Text für die Suche. Viele Randziffern nennen ihr Thema nur im Titel des Kapitels."""
    return f"{chunk.title} > {chunk.chapter}\n{chunk.text}"


class Retriever(Protocol):
    def search(self, question: str, k: int = 5) -> list[Hit]: ...


class ChromaRetriever:
    def __init__(self, embeddings: Embeddings, index_dir: Path) -> None:
        self.db = Chroma(
            collection_name="finma",
            embedding_function=embeddings,
            persist_directory=str(index_dir),
            collection_configuration={"hnsw": {"space": "cosine"}},
        )

    def index(self, chunks: list[Chunk]) -> None:
        """Ersetzt den ganzen Index. Zweimal ausführen darf nichts verdoppeln."""
        self.db.reset_collection()
        self.db.add_texts(
            texts=[searchable_text(c) for c in chunks],
            metadatas=[c.model_dump() for c in chunks],  # enthält den unveränderten Text
            ids=[f"{c.circular}-{c.rz}-{c.part}" for c in chunks],
        )

    def search(self, question: str, k: int = 5) -> list[Hit]:
        """Gibt die k ähnlichsten Abschnitte zurück, beste zuerst.

        Ist der Index leer, wird IndexNotReadyError ausgelöst.
        """
        results = self.db.similarity_search_with_score(question, k=k)
        if not results:
            raise IndexNotReadyError
        hits = []
        for document, distance in results:
            chunk = Chunk(**document.metadata)
            hits.append(Hit(chunk=chunk, score=1 - distance))
        return hits


def load_embeddings() -> Embeddings:
    # Erst hier importieren: Das Laden von torch dauert, und die Tests brauchen es nicht.
    from langchain_huggingface import HuggingFaceEmbeddings

    name = get_settings().embedding_model
    if "e5" not in name:
        return HuggingFaceEmbeddings(model_name=name)
    # E5-Modelle wurden mit diesen Präfixen trainiert und suchen ohne sie schlechter.
    return HuggingFaceEmbeddings(
        model_name=name,
        encode_kwargs={"prompt": "passage: "},
        query_encode_kwargs={"prompt": "query: "},
    )


def build_retriever() -> ChromaRetriever:
    return ChromaRetriever(load_embeddings(), get_settings().index_dir)
