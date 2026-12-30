import pytest

from src.models import IndexNotReadyError
from src.retriever import ChromaRetriever
from tests.helpers import WordEmbeddings, make_chunk

CHUNKS = [
    make_chunk("16", "Risikoanalyse vor Vertragsschluss"),
    make_chunk("32", "Auslagerung mit schriftlichem Vertrag"),
    make_chunk("22", "Verbundenheit im Konzern"),
]


def test_best_match_first_with_metadata(tmp_path):
    retriever = ChromaRetriever(WordEmbeddings(), tmp_path)
    retriever.index(CHUNKS)
    hits = retriever.search("Braucht die Auslagerung einen schriftlichem Vertrag", k=2)
    assert len(hits) == 2
    assert hits[0].chunk == CHUNKS[1]
    assert hits[0].score > hits[1].score


def test_cosine_ignores_vector_length(tmp_path):
    long_text = "Vertrag Auslagerung " * 30
    retriever = ChromaRetriever(WordEmbeddings(), tmp_path)
    retriever.index([make_chunk("1", long_text), make_chunk("2", "Konzern")])
    assert retriever.search("Vertrag Auslagerung", k=1)[0].chunk.rz == "1"


def test_reindex_replaces_and_survives_restart(tmp_path):
    ChromaRetriever(WordEmbeddings(), tmp_path).index(CHUNKS)
    ChromaRetriever(WordEmbeddings(), tmp_path).index(CHUNKS[:2])
    hits = ChromaRetriever(WordEmbeddings(), tmp_path).search("Vertrag", k=5)
    assert {h.chunk.rz for h in hits} == {"16", "32"}


def test_parts_of_same_rz_are_kept(tmp_path):
    parts = [CHUNKS[0], CHUNKS[0].model_copy(update={"part": 2, "text": "Zweiter Teil"})]
    retriever = ChromaRetriever(WordEmbeddings(), tmp_path)
    retriever.index(parts)
    assert {h.chunk.part for h in retriever.search("Teil", k=5)} == {1, 2}


def test_same_rz_in_two_circulars_is_kept(tmp_path):
    other = CHUNKS[0].model_copy(update={"circular": "2017/1"})
    retriever = ChromaRetriever(WordEmbeddings(), tmp_path)
    retriever.index([CHUNKS[0], other])
    hits = retriever.search("Risikoanalyse", k=5)
    assert {h.chunk.circular for h in hits} == {"2018/3", "2017/1"}


def test_empty_index_is_reported(tmp_path):
    with pytest.raises(IndexNotReadyError):
        ChromaRetriever(WordEmbeddings(), tmp_path).search("Vertrag")
