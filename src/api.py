"""HTTP-Schnittstelle. Start: uvicorn src.api:app"""

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import lru_cache
from threading import Lock
from typing import Annotated

import httpx
from fastapi import Depends, FastAPI, Request
from fastapi.responses import JSONResponse
from ollama import ResponseError
from pydantic import BaseModel, ConfigDict, StringConstraints

from src import tracing
from src.chain import Assistant, build_llm
from src.config import get_settings
from src.models import IndexNotReadyError, RefusalReason, Source
from src.retriever import build_retriever


class AskRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    question: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class AskResponse(BaseModel):
    answer: str
    refused: bool
    reason: RefusalReason | None
    sources: list[Source]


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    tracing.shutdown()


app = FastAPI(
    title="FINMA-RAG-Assistent",
    description="Privates Lernprojekt, kein Angebot der FINMA und keine Rechtsberatung.",
    lifespan=lifespan,
)


_build_lock = Lock()


@lru_cache
def _build_assistant() -> Assistant:
    return Assistant(build_retriever(), build_llm(), k=get_settings().top_k)


def get_assistant() -> Assistant:
    # Ohne Sperre laden gleichzeitige erste Anfragen Modell und Index mehrfach.
    with _build_lock:
        return _build_assistant()


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/ask")
def ask(body: AskRequest, assistant: Annotated[Assistant, Depends(get_assistant)]) -> AskResponse:
    answer = assistant.ask(body.question)
    return AskResponse(
        answer=answer.text,
        refused=answer.refused,
        reason=answer.reason,
        sources=answer.sources,
    )


@app.exception_handler(IndexNotReadyError)
def index_not_ready(_: Request, __: IndexNotReadyError) -> JSONResponse:
    detail = "Der Suchindex fehlt. Zuerst `python -m src.ingest` ausführen."
    return JSONResponse({"detail": detail}, status_code=503)


@app.exception_handler(ConnectionError)
@app.exception_handler(httpx.TransportError)
@app.exception_handler(ResponseError)
def model_unavailable(_: Request, __: Exception) -> JSONResponse:
    detail = "Das Sprachmodell ist nicht erreichbar. Läuft Ollama, und ist das Modell geladen?"
    return JSONResponse({"detail": detail}, status_code=503)
