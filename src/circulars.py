"""Die verwendeten Rundschreiben: Quelle, geprüfte Fassung und erwartete Randziffern.

Stand der Prüfung: 30.12.2026, https://www.finma.ch/de/dokumentation/rundschreiben/
"""

from dataclasses import dataclass

_BASE = "https://www.finma.ch/de/~/media/finma/dokumente/dokumentencenter/myfinma/rundschreiben/"


@dataclass(frozen=True)
class Circular:
    number: str
    title: str
    last_change: str
    filename: str
    sha256: str
    expected_rz: tuple[str, ...]

    @property
    def url(self) -> str:
        return f"{_BASE}{self.filename}?sc_lang=de"


def _numbers(first: int, last: int) -> list[str]:
    return [str(n) for n in range(first, last + 1)]


CIRCULARS = (
    Circular(
        number="2023/1",
        title="Operationelle Risiken und Resilienz – Banken",
        last_change="07.12.2022",
        filename="finma-rs-2023-01-20221207.pdf",
        sha256="e9dd582bf53605f31f97e2943a13239656c7432c0a3a229df8a9fed9b3e80ed0",
        expected_rz=tuple(_numbers(1, 114)),
    ),
    Circular(
        number="2018/3",
        title="Outsourcing",
        last_change="04.11.2020",
        filename="finma-rs-2018-03-01012021_de.pdf",
        sha256="6b018044b841542f48ec5fe2bf5bb3e0402c562fe33cd71418dd112a3076c699",
        expected_rz=(
            *_numbers(1, 6),
            "6.1",
            "6.2",
            "6.3",
            *_numbers(7, 13),
            "13.1",
            "13.2",
            "13.3",
            *_numbers(14, 15),
            "15.1",
            *_numbers(16, 18),
            "18.1",
            *_numbers(19, 36),
            "36.1",
            "36.2",
            "36.3",
            *_numbers(37, 39),
        ),
    ),
    Circular(
        number="2017/1",
        title="Corporate Governance – Banken",
        last_change="31.10.2019",
        filename="finma-rs-2017-01-20200101.pdf",
        sha256="e61f8882fa177f908e9a57099b46e7f26392354cfadf8d76c8400c34e0adae1c",
        # Rz 100 bis 104 sind aufgehoben und stehen im PDF als ein Eintrag.
        expected_rz=(*_numbers(1, 99), "100-104", "105"),
    ),
    Circular(
        number="2026/1",
        title="Naturbezogene Finanzrisiken",
        last_change="12.12.2024",
        filename="finma-rs-2026-01.pdf",
        sha256="5da9dd8007835232b29afb5d7b9046da1328c186f604abe8a3bce4949aed108d",
        expected_rz=tuple(_numbers(1, 66)),
    ),
)

BY_NUMBER = {c.number: c for c in CIRCULARS}
