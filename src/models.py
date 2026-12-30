"""Gemeinsame Datentypen. Alle Module tauschen nur diese Objekte aus."""

from typing import Literal

from pydantic import BaseModel, ConfigDict


class Line(BaseModel):
    """Eine Textzeile aus dem PDF, ohne Seitenzahl und hochgestellte Fussnotenziffern."""

    model_config = ConfigDict(frozen=True)

    page: int
    top: float  # Abstand vom oberen Seitenrand in Punkt
    text: str
    size: float  # Fliesstext 10, Fussnoten kleiner, Titel 12 oder 10 fett (dritte Ebene)
    bold: bool = False


class Marker(BaseModel):
    """Eine Randziffer am rechten Rand, auf Höhe der ersten Zeile ihres Absatzes."""

    model_config = ConfigDict(frozen=True)

    page: int
    top: float
    rz: str  # "18", "18.1" oder bei aufgehobenen Bereichen "100-104"


class Chunk(BaseModel):
    """Ein Abschnitt für den Suchindex: eine Randziffer oder ein Teil davon."""

    model_config = ConfigDict(frozen=True)

    circular: str  # "2018/3"
    title: str
    chapter: str
    rz: str
    text: str
    part: int = 1  # Lange Randziffern werden in Teile 1, 2, ... zerlegt


class Hit(BaseModel):
    """Ein Suchtreffer. Höherer Score heisst ähnlicher."""

    model_config = ConfigDict(frozen=True)

    chunk: Chunk
    score: float


class Source(BaseModel):
    circular: str
    title: str
    chapter: str
    rz: str


RefusalReason = Literal["no_basis", "missing_citation", "invalid_citation"]


class Answer(BaseModel):
    text: str
    refused: bool
    reason: RefusalReason | None = None
    sources: list[Source] = []
    hits: list[Hit] = []


class IndexNotReadyError(RuntimeError):
    """Der Suchindex fehlt oder ist leer. Zuerst `python -m src.ingest` ausführen."""
