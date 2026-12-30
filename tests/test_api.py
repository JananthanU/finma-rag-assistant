import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient
from langchain_core.language_models import FakeListChatModel
from langchain_ollama import ChatOllama

from src import api
from src.api import app, get_assistant
from src.chain import Assistant
from src.models import IndexNotReadyError
from tests.helpers import FakeRetriever, make_chunk


@pytest.fixture
def client():
    with TestClient(app) as client:
        yield client
    app.dependency_overrides.clear()


def use(retriever, llm) -> None:
    app.dependency_overrides[get_assistant] = lambda: Assistant(retriever, llm)


def test_health(client):
    assert client.get("/health").json() == {"status": "ok"}


def test_ask_returns_answer_with_source(client):
    llm = FakeListChatModel(responses=["Schriftlich [2018/3 Rz 32]."])
    use(FakeRetriever([make_chunk()]), llm)
    body = client.post("/ask", json={"question": "Welche Form gilt?"}).json()
    assert body["refused"] is False
    assert body["sources"] == [
        {"circular": "2018/3", "title": "Outsourcing", "chapter": "H. Vertrag", "rz": "32"}
    ]


def test_ask_refuses_without_basis(client):
    use(FakeRetriever([make_chunk()]), FakeListChatModel(responses=["KEINE_GRUNDLAGE"]))
    body = client.post("/ask", json={"question": "Wie hoch ist der Leitzins?"}).json()
    assert body["refused"] is True
    assert body["reason"] == "no_basis"
    assert body["sources"] == []


@pytest.mark.parametrize(
    "body", [{}, {"question": "   "}, {"question": "x" * 501}, {"question": "Frage?", "k": 99}]
)
def test_invalid_input_is_rejected(client, body):
    use(FakeRetriever([]), FakeListChatModel(responses=["unbenutzt"]))
    assert client.post("/ask", json=body).status_code == 422


def test_assistant_is_built_once_for_parallel_requests(monkeypatch):
    builds = []

    def slow_build():
        builds.append(1)
        time.sleep(0.05)
        return FakeRetriever([])

    monkeypatch.setattr(api, "build_retriever", slow_build)
    api._build_assistant.cache_clear()
    with ThreadPoolExecutor(4) as pool:
        assistants = list(pool.map(lambda _: get_assistant(), range(4)))
    api._build_assistant.cache_clear()
    assert len(builds) == 1
    assert len({id(a) for a in assistants}) == 1


def test_missing_index_gives_503(client):
    class EmptyRetriever:
        def search(self, question, k=5):
            raise IndexNotReadyError

    use(EmptyRetriever(), FakeListChatModel(responses=["unbenutzt"]))
    response = client.post("/ask", json={"question": "Welche Form gilt?"})
    assert response.status_code == 503
    assert "src.ingest" in response.json()["detail"]


def test_unreachable_model_gives_503(client):
    llm = ChatOllama(model="x", base_url="http://127.0.0.1:9")
    use(FakeRetriever([make_chunk()]), llm)
    response = client.post("/ask", json={"question": "Welche Form gilt?"})
    assert response.status_code == 503
    assert "Ollama" in response.json()["detail"]
