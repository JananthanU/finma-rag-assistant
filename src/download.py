"""Lädt die PDFs von der FINMA-Seite nach data/raw. Aufruf: python -m src.download"""

import hashlib
from pathlib import Path

import httpx

from src.circulars import CIRCULARS
from src.config import get_settings


def download_missing(raw_dir: Path) -> None:
    raw_dir.mkdir(parents=True, exist_ok=True)
    for circular in CIRCULARS:
        target = raw_dir / circular.filename
        if target.exists():
            data = target.read_bytes()
        else:
            print(f"Lade {circular.number} {circular.title}")
            response = httpx.get(circular.url, follow_redirects=True, timeout=30)
            data = response.raise_for_status().content
        if hashlib.sha256(data).hexdigest() != circular.sha256:
            raise RuntimeError(
                f"{circular.filename} weicht von der geprüften Fassung ab. "
                "Auf der FINMA-Seite nachsehen, ob es eine neue Fassung gibt, und danach "
                "Prüfsumme und Randziffern in src/circulars.py anpassen."
            )
        target.write_bytes(data)


if __name__ == "__main__":
    download_missing(get_settings().raw_dir)
