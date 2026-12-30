"""Misst Suche und Ablehnung auf den Testfragen. Aufruf: python -m eval.run_eval"""

import csv
from datetime import datetime
from pathlib import Path

from pydantic import BaseModel

from src import tracing
from src.api import get_assistant
from src.chain import Assistant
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
    # TODO(A7)
    raise NotImplementedError("A7: first_rank")


def hit_rate(rows: list[Row]) -> float:
    """Anteil der beantwortbaren Fragen mit einem richtigen Treffer."""
    # TODO(A7): Welche Fragen gehören in den Nenner?
    raise NotImplementedError("A7: hit_rate")


def mrr(rows: list[Row]) -> float:
    """Mittelwert von 1/Platz über die beantwortbaren Fragen, nicht gefunden zählt 0."""
    # TODO(A7)
    raise NotImplementedError("A7: mrr")


def refusal_rate(rows: list[Row]) -> float:
    """Anteil der unbeantwortbaren Fragen, die abgelehnt wurden."""
    # TODO(A7)
    raise NotImplementedError("A7: refusal_rate")


def evaluate(questions: list[Question], assistant: Assistant) -> list[Row]:
    """Stellt jede Frage einmal und misst die Dauer."""
    # TODO(A7)
    raise NotImplementedError("A7: evaluate")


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
    print(f"| Hit Rate@5 | {hit_rate(rows):.0%} |")
    print(f"| MRR | {mrr(rows):.2f} |")
    print(f"| Ablehnungsquote | {refusal_rate(rows):.0%} |")
    print(f"\nEinzelne Antworten: {target}")


if __name__ == "__main__":
    main()
