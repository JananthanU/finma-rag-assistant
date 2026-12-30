# FINMA-RAG-Assistent

Beantwortet Fragen zur Schweizer Bankenregulierung auf Deutsch und nennt zu jeder Antwort das Rundschreiben und die Randziffer (Rz). Findet er keine Grundlage, lehnt er ab, statt zu raten.

> **Stand: in Arbeit.** Zerlegung und Suche sind fertig und mit Tests geprüft. Die Evaluation fehlt noch, deshalb gibt es noch keine Messwerte.

Privates Lernprojekt. Kein Angebot der FINMA und keine Rechtsberatung. Massgebend sind die Originaltexte auf [finma.ch](https://www.finma.ch/de/dokumentation/rundschreiben/).

## Ergebnis

| Messwert | Bedeutung | Ergebnis |
|---|---|---|
| Hit Rate@5 | Richtige Rz unter den 5 Treffern | noch nicht gemessen |
| MRR | Wie weit oben die richtige Rz steht | noch nicht gemessen |
| Ablehnungsquote | Unbeantwortbare Fragen, die abgelehnt werden | noch nicht gemessen |
| Quellentreue | Antworten, deren Aussagen in der genannten Rz stehen (von Hand geprüft) | noch nicht gemessen |

## Architektur

```mermaid
flowchart LR
    PDF[FINMA-PDFs] --> L[pdf_layout<br>Zeilen und Rz mit Position]
    L --> I[ingest<br>ein Abschnitt pro Rz]
    I --> C[(Chroma)]
    Q[POST /ask] --> S[retriever<br>5 Treffer]
    C --> S
    S --> G[chain<br>Prompt und Sprachmodell]
    G --> P{Jede genannte Rz<br>gefunden?}
    P -->|ja| A[Antwort mit Quellen]
    P -->|nein| N[Ablehnung]
```

**Eine Randziffer ist ein Abschnitt.** Sie ist die kleinste zitierbare Einheit dieser Texte. Damit sind Quellen genau, und die Evaluation kann Treffer direkt vergleichen.

**Randziffern kommen aus der Position, nicht aus dem Text.** In 2023/1 sind alle Randziffern als kleine Bilder eingebettet, in 2018/3 alle ganzzahligen. Beim normalen Auslesen fehlen sie. `src/pdf_layout.py` liest ihre Position am Seitenrand und zählt sie durch. Ein Test vergleicht das Ergebnis mit der vollständigen Liste.

**Quellen werden im Code geprüft.** Nennt das Modell als Quelle eine Randziffer, die nicht unter den Treffern ist, oder gar keine, wird die Antwort verworfen.

## Start

Voraussetzung: [uv](https://docs.astral.sh/uv/) und [Ollama](https://ollama.com).

```bash
git clone https://github.com/JananthanU/finma-rag-assistant && cd finma-rag-assistant
uv sync
ollama pull gemma3:4b
uv run python -m src.ingest
uv run uvicorn src.api:app
```

`src.ingest` lädt die PDFs von der FINMA-Seite, zerlegt sie und füllt den Index. Danach läuft die API auf <http://localhost:8000/docs>:

```bash
curl localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "In welcher Form muss ein Outsourcing vertraglich geregelt sein?"}'
```

Einstellungen und Langfuse-Schlüssel stehen in `.env`, Vorlage ist `.env.example`. Ohne Schlüssel läuft alles, nur ohne Tracing.

Tests und Evaluation:

```bash
uv run pytest
uv run python -m eval.run_eval
```

Mit Docker, nachdem der Index erstellt ist:

```bash
docker build -t finma-rag .
docker run -p 127.0.0.1:8000:8000 -v "$PWD/data:/app/data" --env-file .env \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 finma-rag
```

Der Befehl ist für Docker Desktop und braucht eine `.env`. Bei der ersten Frage lädt der Container das Embedding-Modell nach `data/huggingface`, dafür braucht er Internet.

## Dokumente

| Rundschreiben | Letzte Änderung | Randziffern |
|---|---|---|
| 2023/1 Operationelle Risiken und Resilienz – Banken | 07.12.2022 | 114 |
| 2018/3 Outsourcing | 04.11.2020 | 50 |
| 2017/1 Corporate Governance – Banken | 31.10.2019 | 105, davon 5 aufgehoben |
| 2026/1 Naturbezogene Finanzrisiken | 12.12.2024 | 66 |

Alle vier standen am 30.12.2026 auf der FINMA-Liste der geltenden Rundschreiben. Die PDFs liegen nicht im Repo, weil ihre Weitergabe laut FINMA eine Zustimmung braucht. Weicht eine Datei von der geprüften Fassung ab, bricht der Import ab. Bereits geladene PDFs werden nicht erneut mit der FINMA-Seite verglichen.

## Grenzen

- Geprüft wird, ob die genannte Randziffer gefunden wurde, nicht ob sie die Aussage stützt. Das misst nur die Quellentreue, und die wird von Hand bestimmt.
- Fussnoten, Anhänge und Querverweise zwischen Randziffern werden nicht ausgewertet.
- In der CI laufen die Tests ohne die FINMA-PDFs. Die Prüfung auf fehlende Randziffern läuft deshalb nur lokal.
- Es gibt keine Anmeldung und kein Anfragelimit. Die API ist nur für den lokalen Betrieb gedacht.
