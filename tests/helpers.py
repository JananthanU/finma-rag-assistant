"""Ersatz für Suche und Embeddings, damit Tests ohne Modelle laufen."""

import math
import re
import zlib

import pytest
from langchain_core.embeddings import Embeddings

from src.models import Chunk, Hit


def todo(task: str) -> pytest.MarkDecorator:
    """Erlaubt nur NotImplementedError. Ein falsches Ergebnis lässt den Test scheitern."""
    return pytest.mark.xfail(raises=NotImplementedError, reason=f"{task} noch offen")


def make_chunk(rz: str = "32", text: str = "Es braucht einen schriftlichen Vertrag.") -> Chunk:
    return Chunk(circular="2018/3", title="Outsourcing", chapter="H. Vertrag", rz=rz, text=text)


class FakeRetriever:
    def __init__(self, chunks: list[Chunk]) -> None:
        self.chunks = chunks

    def search(self, question: str, k: int = 5) -> list[Hit]:
        return [Hit(chunk=c, score=1.0) for c in self.chunks[:k]]


class WordEmbeddings(Embeddings):
    """Texte mit gemeinsamen Wörtern sind sich ähnlich. Die Vektoren sind nicht normiert."""

    def embed_query(self, text: str) -> list[float]:
        vector = [0.0] * 256
        for word in re.findall(r"\w+", text.lower()):
            vector[zlib.crc32(word.encode()) % 256] += 1.0
        return vector if math.hypot(*vector) else [1.0] * 256

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self.embed_query(t) for t in texts]
