"""Misst Suche und Ablehnung auf den Testfragen. Aufruf: python -m eval.run_eval"""

import csv
from datetime import datetime
from pathlib import Path
from statistics import median
from time import perf_counter

from pydantic import BaseModel

from src import tracing
from src.api import get_assistant
from src.chain import Assistant
from src.config import get_settings
from src.models import RefusalReason

EVAL_DIR = Path(__file__).resolve().parent


class Question(BaseModel):
    id: str
    question: str
    expected: list[str]  # ["2018/3 Rz 32"], leer = in den Dokumenten nicht beantwortbar


class Row(BaseModel):
    """Ergebnis einer Frage, eine Zeile der Ergebnistabelle."""

    id: str
    question: str
    expected: list[str]
    found: list[str]  # Treffer der Suche in Reihenfolge, gleiche Schreibweise wie `expected`
    rank: int | None  # Platz des ersten richtigen Treffers ab 1, None = nicht gefunden
    refused: bool
    reason: RefusalReason | None
    answer: str
    seconds: float


def load_questions(path: Path = EVAL_DIR / "questions.jsonl") -> list[Question]:
    lines = path.read_text(encoding="utf-8").splitlines()
    return [Question.model_validate_json(line) for line in lines if line.strip()]


def first_rank(expected: list[str], found: list[str]) -> int | None:
    """Platz des ersten Treffers, der in `expected` steht, gezählt ab 1."""
    for rank, reference in enumerate(found, start=1):
        if reference in expected:
            return rank
    return None


def hit_rate(rows: list[Row]) -> float:
    """Anteil der beantwortbaren Fragen mit einem richtigen Treffer."""
    answerable = [row for row in rows if row.expected]
    hits = [row for row in answerable if row.rank is not None]
    return len(hits) / len(answerable)


def mrr(rows: list[Row]) -> float:
    """Mittelwert von 1/Platz über die beantwortbaren Fragen, nicht gefunden zählt 0."""
    answerable = [row for row in rows if row.expected]
    return sum(1 / row.rank for row in answerable if row.rank is not None) / len(answerable)


def refusal_rate(rows: list[Row]) -> float:
    """Anteil der unbeantwortbaren Fragen, die abgelehnt wurden."""
    unanswerable = [row for row in rows if not row.expected]
    return sum(row.refused for row in unanswerable) / len(unanswerable)


def false_refusal_rate(rows: list[Row]) -> float:
    """Anteil der beantwortbaren Fragen, die zu Unrecht abgelehnt wurden.

    Ohne diesen Wert erreicht ein System, das immer ablehnt, eine Ablehnungsquote von 100 %.
    """
    answerable = [row for row in rows if row.expected]
    return sum(row.refused for row in answerable) / len(answerable)


def evaluate(questions: list[Question], assistant: Assistant) -> list[Row]:
    """Stellt jede Frage einmal und misst die Dauer."""
    rows = []
    for question in questions:
        start = perf_counter()
        answer = assistant.ask(question.question)
        seconds = perf_counter() - start
        found = [f"{hit.chunk.circular} Rz {hit.chunk.rz}" for hit in answer.hits]
        rows.append(
            Row(
                id=question.id,
                question=question.question,
                expected=question.expected,
                found=found,
                rank=first_rank(question.expected, found),
                refused=answer.refused,
                reason=answer.reason,
                answer=answer.text,
                seconds=seconds,
            )
        )
    return rows


def main() -> None:
    try:
        rows = evaluate(load_questions(), get_assistant())
    finally:
        tracing.shutdown()

    target = EVAL_DIR / "results" / f"{datetime.now():%Y-%m-%d_%H%M%S}.csv"
    target.parent.mkdir(exist_ok=True)
    with target.open("w", encoding="utf-8", newline="") as file:
        # Die Quellentreue wird in der letzten Spalte von Hand eingetragen (ja/nein).
        writer = csv.DictWriter(file, [*Row.model_fields, "quellentreu"])
        writer.writeheader()
        writer.writerows(row.model_dump() for row in rows)

    print("| Messwert | Ergebnis |\n|---|---|")
    print(f"| Hit Rate@{get_settings().top_k} | {hit_rate(rows):.0%} |")
    print(f"| MRR | {mrr(rows):.2f} |")
    print(f"| Ablehnungsquote | {refusal_rate(rows):.0%} |")
    print(f"| Zu Unrecht abgelehnt | {false_refusal_rate(rows):.0%} |")
    print(f"| Dauer pro Frage (Median) | {median(row.seconds for row in rows):.1f} s |")
    print(f"\nEinzelne Antworten: {target}")


if __name__ == "__main__":
    main()
