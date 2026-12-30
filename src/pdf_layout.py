"""Liest Textzeilen und Randziffern mit ihrer Position aus den FINMA-PDFs.

Warum nicht einfach Text auslesen? In 2023/1 sind alle Randziffern kleine Bilder, in 2018/3 alle
ganzzahligen. Im ausgelesenen Text fehlen sie deshalb. Ihre Position ist aber bekannt, und
ganzzahlige Randziffern sind lückenlos nummeriert. Also zählt `number_markers` die Bilder in
Lesereihenfolge durch. Eingefügte Randziffern wie 18.1 stehen als Text im PDF.
"""

import re
from pathlib import Path

import pdfplumber

from src.models import Line, Marker

FIRST_CONTENT_PAGE = 3  # Seite 1: Titelblatt, Seite 2: Inhaltsverzeichnis
MARGIN_X = 505  # Rechts davon stehen nur Randziffern
FOOTER_TOP = 790
MAX_MARKER_WIDTH = 25
MIN_FONT_SIZE = 7  # Kleinere Ziffern sind Verweise auf Fussnoten

IMAGE = None  # Platzhalter für eine Randziffer, die im PDF ein Bild ist

RawMarker = tuple[int, float, str | None]


def number_markers(raw: list[RawMarker]) -> list[Marker]:
    """Macht aus Rohmarken (Seite, Höhe, Text oder IMAGE) nummerierte Randziffern."""
    markers: list[Marker] = []
    last = 0
    range_start: tuple[int, float, str] | None = None
    for page, top, text in sorted(raw, key=lambda m: (m[0], m[1])):
        if text is IMAGE:
            last += 1
            markers.append(Marker(page=page, top=top, rz=str(last)))
            continue
        # Der Stern markiert nur, dass die Randziffer geändert wurde.
        rz = text.replace("*", "").strip()
        if not rz:
            continue
        if re.fullmatch(r"\d+-", rz):  # "100*-" und darunter "104*"
            range_start = (page, top, rz)
            continue
        if not re.fullmatch(r"\d+(\.\d+)?", rz):
            raise ValueError(f"Unerwarteter Text am Rand von Seite {page}: {text!r}")
        last = int(rz.split(".")[0])
        if range_start:
            page, top, start = range_start
            rz, range_start = start + rz, None
        markers.append(Marker(page=page, top=top, rz=rz))
    return markers


def read_layout(path: Path) -> tuple[list[Line], list[Marker]]:
    """Gibt Textzeilen und Randziffern in Lesereihenfolge zurück."""
    lines: list[Line] = []
    raw: list[RawMarker] = []
    with pdfplumber.open(path) as pdf:
        for number, page in enumerate(pdf.pages, start=1):
            if number < FIRST_CONTENT_PAGE or _is_appendix(page):
                continue
            body = page.crop((0, 0, MARGIN_X, FOOTER_TOP)).filter(_is_body_object)
            for line in body.extract_text_lines(x_tolerance=1.5):
                chars = [c for c in line["chars"] if c["text"].strip()]
                sizes = [round(c["size"], 1) for c in chars]
                lines.append(
                    Line(
                        page=number,
                        top=round(line["top"], 1),
                        text=line["text"].strip(),
                        size=max(set(sizes), key=sizes.count),
                        bold=all("Bold" in c["fontname"] for c in chars),
                    )
                )
            margin = page.crop((MARGIN_X, 0, page.width, FOOTER_TOP))
            raw += [(number, round(w["top"], 1), w["text"]) for w in margin.extract_words()]
            raw += [
                (number, round(i["top"], 1), IMAGE)
                for i in page.images
                if i["x0"] > MARGIN_X and i["x1"] - i["x0"] < MAX_MARKER_WIDTH
            ]
    return lines, number_markers(raw)


def _is_body_object(obj: dict) -> bool:
    if obj["object_type"] != "char" or obj["size"] >= MIN_FONT_SIZE:
        return True
    # Hochgestellte Buchstaben gehören zum Text, zum Beispiel "Art. 4quinquies BankG".
    return not obj["text"].isdigit()


def _is_appendix(page: pdfplumber.page.Page) -> bool:
    """Anhang und Änderungsverzeichnis haben keine Randziffern."""
    start = (page.extract_text() or "").lstrip()
    return start.startswith(("Anhang", "Verzeichnis der"))
