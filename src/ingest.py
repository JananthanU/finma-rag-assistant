"""Zerlegt die Rundschreiben in Randziffern und füllt den Index. Aufruf: python -m src.ingest"""

import re

from src.circulars import CIRCULARS, Circular
from src.config import get_settings
from src.download import download_missing
from src.models import Chunk, Line, Marker
from src.pdf_layout import read_layout
from src.retriever import build_retriever

MAX_CHARS = 1500


def join_lines(parts: list[str]) -> str:
    text = ""
    for part in parts:
        if not text.endswith("-") or part.startswith(("und ", "oder ")):
            text = text + " " + part
        elif part[0].isupper():
            text = text + part
        else:
            text = text[:-1] + part
    return text.strip()


def title_level(line: Line) -> int:
    if line.size == 12 and line.bold:
        return 1
    if line.size == 12:
        return 2
    if line.bold:
        return 3
    return 0


def split_into_rz(lines: list[Line], markers: list[Marker], circular: Circular) -> list[Chunk]:
    """Bildet pro Randziffer einen Abschnitt, lange Randziffern werden weiter geteilt.

    Erwartet wird:
    - Jede Zeile gehört zur letzten Randziffer, die auf gleicher Höhe oder darüber steht,
      auch über einen Seitenwechsel hinweg. Marke und Zeile weichen bis zu 2 Punkt ab.
    - Steht zwischen einem Titel und der nächsten Randziffer ein Einleitungssatz ohne Nummer
      ("Dieses Rundschreiben gilt für:"), gehört er zur nächsten Randziffer.
    - Titel gehören nicht zum Text, sondern in `chapter`, Ebenen getrennt mit " > ". Es gibt drei:
      Grösse 12 fett, Grösse 12 normal, Grösse 10 fett. Ein Titel kann über zwei Zeilen gehen.
    - Fussnoten gehören nicht zum Text.
    - Silbentrennung am Zeilenende ist aufgelöst: "Tren-" + "nung" wird "Trennung",
      "Compliance-" + "Funktion" wird "Compliance-Funktion", und "Kontroll-" +
      "und Minderungsmassnahmen" wird "Kontroll- und Minderungsmassnahmen".
    """

    path = ["", "", ""]
    previous_level = 0
    rz = ""
    waiting = list(markers)
    texts = {}
    chapters = {}
    intro = []
    for line in lines:
        if line.size < 10:
            continue
        level = title_level(line)
        if level > 0:
            if level == previous_level:
                path[level - 1] = join_lines([path[level - 1], line.text])
            else:
                path[level - 1] = line.text
                path[level:] = [""] * (3 - level)
            previous_level = level
            rz = ""
            continue
        previous_level = 0
        if waiting and waiting[0].page == line.page and waiting[0].top <= line.top + 3:
            rz = waiting.pop(0).rz
            texts[rz] = intro
            intro = []
            chapters[rz] = " > ".join(title for title in path if title)
        if rz == "":
            intro.append(line.text)
        else:
            texts[rz].append(line.text)

    chunks = []
    for rz in texts:
        parts = split_long(join_lines(texts[rz]))
        for number, text in enumerate(parts, start=1):
            chunk = Chunk(
                circular=circular.number,
                title=circular.title,
                chapter=chapters[rz],
                rz=rz,
                text=text,
                part=number,
            )
            chunks.append(chunk)
    return chunks


def split_long(text: str, max_chars: int = MAX_CHARS) -> list[str]:
    """Teilt Text an Satzgrenzen in Stücke von höchstens max_chars Zeichen."""
    parts = []
    current = ""
    for sentence in re.split(r"(?<=[.;:!?]) (?=[A-ZÄÖÜ•])", text):
        if current and len(current) + 1 + len(sentence) > max_chars:
            parts.append(current)
            current = sentence
        else:
            current = f"{current} {sentence}".strip()
    parts.append(current)
    return parts


def load_chunks() -> list[Chunk]:
    raw_dir = get_settings().raw_dir
    chunks: list[Chunk] = []
    for circular in CIRCULARS:
        lines, markers = read_layout(raw_dir / circular.filename)
        chunks += split_into_rz(lines, markers, circular)
    return chunks


def main() -> None:
    settings = get_settings()
    download_missing(settings.raw_dir)
    chunks = load_chunks()

    # Zum Kontrollieren von Hand, ein Abschnitt pro Zeile.
    review = settings.data_dir / "chunks.jsonl"
    review.write_text("".join(c.model_dump_json() + "\n" for c in chunks), encoding="utf-8")

    build_retriever().index(chunks)
    print(f"{len(chunks)} Abschnitte im Index, zum Nachlesen in {review}")


if __name__ == "__main__":
    main()
