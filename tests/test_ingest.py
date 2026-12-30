import re

import pytest

from src.circulars import CIRCULARS, Circular
from src.config import get_settings
from src.ingest import MAX_CHARS, split_into_rz, split_long
from src.models import Chunk, Line, Marker
from src.pdf_layout import read_layout

CIRCULAR = Circular("2099/1", "Testrundschreiben", "", "", "", ())

LINES = [
    Line(page=3, top=100, size=12, bold=True, text="I. Zweck"),
    Line(page=3, top=120, size=10, text="Dieser Text prüft die Silbentren-"),
    Line(page=3, top=133, size=10, text="nung am Zeilenende."),
    Line(page=3, top=160, size=12, text="A. Kontrolle"),
    Line(page=3, top=180, size=10, text="Es braucht Kontroll-"),
    Line(page=3, top=193, size=10, text="und Minderungsmassnahmen auf"),
    Line(page=3, top=700, size=7.6, text="Dies ist eine Fussnote."),
    Line(page=4, top=100, size=10, text="allen Stufen."),
    Line(page=4, top=119, size=10, text="Eingefügter Absatz zur Compliance-"),
    Line(page=4, top=132, size=10, text="Funktion."),
    Line(page=4, top=150, size=12, bold=True, text="II. Titel über zwei Zei-"),
    Line(page=4, top=164, size=12, bold=True, text="len"),
    Line(page=4, top=190, size=12, text="A. Untertitel"),
    Line(page=4, top=210, size=10, bold=True, text="a) Dritte Ebene"),
    Line(page=4, top=230, size=10, text="Einleitung ohne Nummer:"),
    Line(page=4, top=250, size=10, text="Letzter Absatz."),
]
MARKERS = [
    Marker(page=3, top=120.7, rz="1"),
    Marker(page=3, top=181.5, rz="2"),
    Marker(page=4, top=119, rz="2.1"),
    Marker(page=4, top=249.5, rz="3"),
]


@pytest.fixture
def chunks() -> dict[str, Chunk]:
    return {c.rz: c for c in split_into_rz(LINES, MARKERS, CIRCULAR)}


def test_one_chunk_per_rz_with_metadata(chunks):
    assert list(chunks) == ["1", "2", "2.1", "3"]
    assert (chunks["1"].circular, chunks["1"].title) == ("2099/1", "Testrundschreiben")


def test_hyphenation(chunks):
    assert chunks["1"].text == "Dieser Text prüft die Silbentrennung am Zeilenende."
    assert "Kontroll- und Minderungsmassnahmen" in chunks["2"].text
    assert chunks["2.1"].text == "Eingefügter Absatz zur Compliance-Funktion."


def test_text_continues_on_next_page_without_footnote(chunks):
    assert chunks["2"].text.endswith("Minderungsmassnahmen auf allen Stufen.")


def test_chapter_path(chunks):
    assert chunks["1"].chapter == "I. Zweck"
    assert chunks["2"].chapter == "I. Zweck > A. Kontrolle"
    assert chunks["2.1"].chapter == "I. Zweck > A. Kontrolle"
    assert chunks["3"].chapter == "II. Titel über zwei Zeilen > A. Untertitel > a) Dritte Ebene"


def test_intro_after_title_belongs_to_next_rz(chunks):
    assert chunks["3"].text == "Einleitung ohne Nummer: Letzter Absatz."


def test_split_long_keeps_every_sentence():
    sentences = [f"Dies ist Satz Nummer {i}." for i in range(20)]
    parts = split_long(" ".join(sentences), max_chars=100)
    assert all(len(p) <= 100 for p in parts)
    assert " ".join(parts) == " ".join(sentences)
    assert all(p.endswith(".") for p in parts)


def test_long_rz_becomes_numbered_parts():
    lines = [Line(page=3, top=100 + i, size=10, text=f"Das ist Satz {i}.") for i in range(200)]
    parts = split_into_rz(lines, [Marker(page=3, top=100, rz="7")], CIRCULAR)
    assert len(parts) > 1
    assert [p.part for p in parts] == list(range(1, len(parts) + 1))
    assert {p.rz for p in parts} == {"7"}


@pytest.mark.parametrize("circular", CIRCULARS, ids=lambda c: c.number)
def test_no_rz_missing(circular: Circular):
    path = get_settings().raw_dir / circular.filename
    if not path.exists():
        pytest.skip("PDF fehlt, zuerst `python -m src.download` ausführen")
    lines, markers = read_layout(path)
    chunks = split_into_rz(lines, markers, circular)
    subtitles = [line.text for line in lines if line.bold and line.size < 11]
    assert tuple(dict.fromkeys(c.rz for c in chunks)) == circular.expected_rz
    for chunk in chunks:
        assert chunk.text and chunk.chapter
        assert len(chunk.text) <= MAX_CHARS
        assert not re.search(r"[a-zäöü]- (?!und |oder |bzw|/)[A-ZÄÖÜa-zäöü]", chunk.text), chunk.rz
        assert not any(title in chunk.text for title in subtitles), chunk.rz
