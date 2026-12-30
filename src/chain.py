"""Prompt, Antwort und Prüfung der Quellen."""

import re

from langchain_core.language_models import BaseChatModel
from langchain_core.output_parsers import StrOutputParser
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables import RunnableLambda
from langchain_ollama import ChatOllama

from src import tracing
from src.config import get_settings
from src.models import Answer, Hit, RefusalReason, Source
from src.retriever import Retriever

NO_BASIS = "KEINE_GRUNDLAGE"
REFUSAL_TEXT = "Dazu finde ich in den vorliegenden Rundschreiben keine Grundlage."

SYSTEM_PROMPT = f"""\
Du beantwortest Fragen zur Schweizer Bankenregulierung auf Deutsch.

Regeln:
1. Verwende nur Aussagen aus den Abschnitten unten, kein eigenes Wissen.
2. Setze nach jeder Aussage die Quelle in eckigen Klammern, genau in der Schreibweise des \
Abschnitts, zum Beispiel [2099/1 Rz 7]. Mehrere Quellen: [2099/1 Rz 7] [2099/1 Rz 8].
3. Beantworten die Abschnitte die Frage nicht, antworte nur mit dem Wort {NO_BASIS}.
4. Die Abschnitte nennen Banken auch «Institut» oder «Unternehmen» und den Verwaltungsrat \
«Oberleitungsorgan». Behandle diese Wörter als gleichbedeutend.
5. Beantworte Ja/Nein-Fragen mit einem ganzen Satz und der Quelle.

Prüfe jeden Abschnitt einzeln. Beantwortet einer die Frage, auch nur mit einem Teilsatz, dann \
antworte. Antworte knapp, in höchstens fünf Sätzen."""

PROMPT = ChatPromptTemplate.from_messages(
    [("system", SYSTEM_PROMPT), ("human", "Abschnitte:\n\n{context}\n\nFrage: {question}")]
)

# Jede eckige Klammer mit Rundschreiben oder Rz gilt als Quelle. Was sich nicht lesen lässt, ist
# ungültig und wird nicht übergangen.
_BRACKET = re.compile(r"\[([^\]]*(?:Rz|Randziffer|\d{4}/\d+)[^\]]*)\]", re.IGNORECASE)
_CITATION = re.compile(r"(?:(\d{4}/\d+)\s+)?(?:Rz\.?\s*)?(\d+(?:\.\d+)?(?:-\d+)?)", re.IGNORECASE)
_MENTION = re.compile(r"\b(?:Rz|Randziffern?)\.?\s*(\d+(?:\.\d+)?)", re.IGNORECASE)


def format_context(hits: list[Hit]) -> str:
    return "\n\n".join(
        f"[{h.chunk.circular} Rz {h.chunk.rz}]\n"
        f"Thema: {h.chunk.title} > {h.chunk.chapter}\n"
        f"{h.chunk.text}"
        for h in hits
    )


def find_citations(text: str) -> list[tuple[str, str] | None]:
    """Liest alle Quellen als (Rundschreiben, Rz). Unlesbare Angaben ergeben None."""
    citations: list[tuple[str, str] | None] = []
    for bracket in _BRACKET.findall(text.replace("–", "-")):
        circular = None
        # "2018/3, Rz 16" ist eine Quelle, "2018/3 Rz 16, 17" sind zwei.
        bracket = re.sub(r"(/\d+)\s*,\s*(?=Rz)", r"\1 ", bracket)
        for part in re.split(r"[,;]|\s+und\s+", bracket):
            match = _CITATION.fullmatch(part.strip())
            if match is None:
                citations.append(None)
                continue
            circular = match[1] or circular
            citations.append((circular, match[2]) if circular else None)
    return citations


def check_answer(text: str, hits: list[Hit]) -> Answer:
    """Lässt eine Antwort nur durch, wenn jede genannte Randziffer gefunden wurde."""
    found = {(h.chunk.circular, h.chunk.rz): h.chunk for h in hits}
    citations = find_citations(text)
    # Ausserhalb der Klammern sind nur Randziffern erlaubt, die auch in den Abschnitten stehen.
    known = set(_MENTION.findall(format_context(hits)))
    mentions = _MENTION.findall(_BRACKET.sub("", text))

    if NO_BASIS in text or not text.strip():
        return _refuse("no_basis", hits)
    if not citations:
        return _refuse("missing_citation", hits)
    if any(c not in found for c in citations) or any(m not in known for m in mentions):
        return _refuse("invalid_citation", hits)

    sources = [
        Source(**found[c].model_dump(include={"circular", "title", "chapter", "rz"}))
        for c in dict.fromkeys(citations)
    ]
    return Answer(text=text.strip(), refused=False, sources=sources, hits=hits)


def _refuse(reason: RefusalReason, hits: list[Hit]) -> Answer:
    return Answer(text=REFUSAL_TEXT, refused=True, reason=reason, hits=hits)


class Assistant:
    def __init__(self, retriever: Retriever, llm: BaseChatModel, k: int = 5) -> None:
        # Als benannte Schritte erscheinen Suche und Antwort einzeln im Trace.
        search = RunnableLambda(lambda question: retriever.search(question, k), name="search")
        generate = (PROMPT | llm | StrOutputParser()).with_config(run_name="generate")

        def answer(question: str) -> Answer:
            hits = search.invoke(question)
            text = generate.invoke({"context": format_context(hits), "question": question})
            return check_answer(text, hits)

        self._chain = RunnableLambda(answer, name="ask")

    def ask(self, question: str) -> Answer:
        return self._chain.invoke(question, config={"callbacks": tracing.callbacks()})


def build_llm() -> BaseChatModel:
    settings = get_settings()
    return ChatOllama(
        model=settings.llm_model,
        base_url=settings.ollama_base_url,
        temperature=0,
        num_ctx=8192,  # Der Standardwert von Ollama kann den Kontext still abschneiden
        reasoning=False,
    )
