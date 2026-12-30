# RAG Assistant for FINMA Circulars

Answers questions about Swiss banking regulation in German and names the circular and the margin number (Randziffer, Rz) behind every answer. If the circulars offer no basis, it refuses instead of guessing.

`Python` `RAG` `LangChain` `Chroma` `Ollama` `FastAPI` `Langfuse` `Docker`

> **Status: in progress.** Parsing, search, answer check and API are implemented and covered by tests. The evaluation is still open, so there are no quality results yet, and the full pipeline has not been run with the real language model.

---

## Results

Planned on 20 test questions, 4 of them not answerable from the documents:

| Metric | Meaning | Result |
|---|---|---|
| Hit Rate@5 | Correct Rz among the 5 search results | not measured yet |
| MRR | How high the correct Rz is ranked | not measured yet |
| Refusal rate | Unanswerable questions that are refused | not measured yet |
| Faithfulness | Answers supported by the cited Rz, checked by hand | not measured yet |

## Approach

```mermaid
flowchart LR
    PDF[FINMA PDFs] --> L[pdf_layout<br>lines and Rz with position]
    L --> I[ingest<br>one section per Rz]
    I --> C[(Chroma)]
    Q[POST /ask] --> S[retriever<br>5 results]
    C --> S
    S --> G[chain<br>prompt and language model]
    G --> P{Every cited Rz<br>found?}
    P -->|yes| A[Answer with sources]
    P -->|no| N[Refusal]
```

| Step | What was done |
|---|---|
| **1. Parsing** | Text lines with position and font size from the PDF, margin numbers from their position on the page |
| **2. Sections** | One section per Rz with circular, title and chapter path. Footnotes removed, words split at line ends joined again |
| **3. Search** | Embeddings with `multilingual-e5-small`, cosine similarity in Chroma, top 5 |
| **4. Answer** | `gemma3:4b` runs locally in Ollama and may only use the sections found |
| **5. Source check** | An answer without a source, or with an Rz that was not found, is rejected in code |
| **6. Operation** | FastAPI with `POST /ask` and `GET /health`, optional tracing with Langfuse, tests in GitHub Actions |

## Key Findings

**One margin number is one section.** The Rz is the smallest unit that can be cited in these texts. Sources are therefore exact, and the evaluation can compare search results directly. The four circulars give 331 sections, the longest with 980 characters.

**Many margin numbers are missing from the extracted text.** In 2023/1 all of them are embedded as small images, in 2018/3 all whole numbers. The parser reads their position at the page margin and counts them. A test compares the result with the full list for each circular.

**Hyphens at line ends need three rules.** 320 of 324 are syllable breaks and are removed. The others belong to the word, as in "Kontroll- und Minderungsmassnahmen" or "Compliance-Funktion", and stay.

## Data

| Circular | Last amended | Margin numbers |
|---|---|---|
| 2023/1 Operationelle Risiken und Resilienz – Banken | 07.12.2022 | 114 |
| 2018/3 Outsourcing | 04.11.2020 | 50 |
| 2017/1 Corporate Governance – Banken | 31.10.2019 | 105, of which 5 repealed |
| 2026/1 Naturbezogene Finanzrisiken | 12.12.2024 | 66 |

All four were on FINMA's list of circulars in force on 30 December 2026. The PDFs are not stored in this repository, because FINMA requires consent for reproduction. The program downloads them from [finma.ch](https://www.finma.ch/de/dokumentation/rundschreiben/) on the first run and verifies a SHA-256 checksum.

## Reproducibility

Requires [uv](https://docs.astral.sh/uv/) and [Ollama](https://ollama.com).

```bash
git clone https://github.com/JananthanU/finma-rag-assistant && cd finma-rag-assistant
uv sync
ollama pull gemma3:4b
uv run python -m src.ingest
uv run uvicorn src.api:app
```

The API then runs at <http://localhost:8000/docs>:

```bash
curl localhost:8000/ask -H 'Content-Type: application/json' \
  -d '{"question": "In welcher Form muss ein Outsourcing vertraglich geregelt sein?"}'
```

Settings and Langfuse keys go into `.env`, see `.env.example`. Without keys everything works except tracing.

**Tests**

```bash
uv run pytest
```

**Docker**

After the index has been created. The command is for Docker Desktop, needs a `.env` file and has not been tested yet. On the first question the container downloads the embedding model to `data/huggingface`.

```bash
docker build -t finma-rag .
docker run -p 127.0.0.1:8000:8000 -v "$PWD/data:/app/data" --env-file .env \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 finma-rag
```

## Limitations

- The source check tests whether the cited Rz was found, not whether it supports the statement. Only the faithfulness metric covers that, and it is checked by hand.
- Footnotes, annexes and cross-references between margin numbers are not used.
- GitHub Actions runs without the FINMA PDFs. The check for missing margin numbers therefore only runs locally.
- PDFs that are already downloaded are not compared with the FINMA website again.
- There is no login and no rate limit. The API is meant for local use only.
- Private learning project, not a FINMA service and not legal advice. The original texts on finma.ch are authoritative.
