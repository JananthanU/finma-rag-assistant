"""Vergleicht Suchvarianten ohne Sprachmodell. Aufruf: python -m eval.compare_search

Mit `--min-hit-rate 0.9` endet das Programm mit Fehler, wenn die eingesetzte Suche darunter liegt.
Die CI nutzt das als Qualitätsschranke.
"""

import argparse
import math
import re
import sys
from collections import Counter

import numpy as np

from eval.run_eval import first_rank, load_questions
from src.config import get_settings
from src.download import download_missing
from src.ingest import load_chunks
from src.models import Chunk
from src.retriever import load_embeddings, searchable_text

K = 5
IN_USE = "Vektor, mit Titel und Kapitel"


def words(text: str) -> list[str]:
    return re.findall(r"\w+", text.lower())


def bm25_scores(question: str, texts: list[str], k1: float = 1.5, b: float = 0.75) -> np.ndarray:
    """Stichwortsuche: Seltene gemeinsame Wörter zählen viel, lange Texte etwas weniger."""
    documents = [Counter(words(text)) for text in texts]
    lengths = np.array([document.total() for document in documents])
    scores = np.zeros(len(texts))
    for word in set(words(question)):
        counts = np.array([document[word] for document in documents])
        containing = np.count_nonzero(counts)
        rarity = math.log(1 + (len(texts) - containing + 0.5) / (containing + 0.5))
        scores += (
            rarity * counts * (k1 + 1) / (counts + k1 * (1 - b + b * lengths / lengths.mean()))
        )
    return scores


def fuse(*rankings: list[int]) -> list[int]:
    """Hybridsuche mit Reciprocal Rank Fusion: Wer in beiden Listen weit oben steht, gewinnt."""
    scores: Counter[int] = Counter()
    for ranking in rankings:
        for rank, index in enumerate(ranking, start=1):
            scores[index] += 1 / (60 + rank)
    return [index for index, _ in scores.most_common()]


def rank_all(question: str, chunks: list[Chunk], vectors: dict[str, np.ndarray], query) -> dict:
    def best_first(scores: np.ndarray) -> list[int]:
        return np.argsort(-scores, kind="stable").tolist()

    keyword = best_first(bm25_scores(question, [searchable_text(c) for c in chunks]))
    plain = best_first(vectors["plain"] @ query)
    context = best_first(vectors["context"] @ query)
    return {
        "Stichwort (BM25), mit Titel und Kapitel": keyword,
        "Vektor, nur Text": plain,
        IN_USE: context,
        "Hybrid, mit Titel und Kapitel": fuse(keyword, context),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-hit-rate", type=float, default=0.0)
    minimum = parser.parse_args().min_hit_rate

    download_missing(get_settings().raw_dir)
    chunks = load_chunks()
    references = [f"{c.circular} Rz {c.rz}" for c in chunks]
    embeddings = load_embeddings()

    def embed(texts: list[str]) -> np.ndarray:
        vectors = np.array(embeddings.embed_documents(texts))
        return vectors / np.linalg.norm(vectors, axis=1, keepdims=True)

    vectors = {
        "plain": embed([c.text for c in chunks]),
        "context": embed([searchable_text(c) for c in chunks]),
    }

    ranks: dict[str, list[int | None]] = {}
    for question in (q for q in load_questions() if q.expected):
        query = np.array(embeddings.embed_query(question.question))
        for name, order in rank_all(question.question, chunks, vectors, query).items():
            found = [references[index] for index in order[:K]]
            ranks.setdefault(name, []).append(first_rank(question.expected, found))

    print(f"| Suche | Hit Rate@{K} | MRR | Plätze pro Frage |\n|---|---|---|---|")
    for name, places in ranks.items():
        hits = [place for place in places if place]
        mrr = sum(1 / place for place in hits) / len(places)
        shown = " ".join(str(place or "–") for place in places)
        print(f"| {name} | {len(hits)}/{len(places)} | {mrr:.2f} | {shown} |")

    in_use = ranks[IN_USE]
    rate = sum(place is not None for place in in_use) / len(in_use)
    if rate < minimum:
        sys.exit(f"Hit Rate@{K} ist {rate:.0%}, verlangt sind {minimum:.0%}")


if __name__ == "__main__":
    main()
