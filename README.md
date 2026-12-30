# RAG Assistant for FINMA Circulars

Answers questions about Swiss banking regulation in German and names the circular and the margin number (Randziffer, Rz) behind every answer. If the circulars offer no basis, it refuses instead of guessing.

`Python` `RAG` `LangChain` `Chroma` `Ollama` `FastAPI` `Langfuse` `Docker`

> **For 13 of 16 answerable test questions the correct margin number is among the top 5 search results. All 4 unanswerable questions are refused, and 3 of the 16 answerable ones are refused by mistake.** Everything runs locally with a 4-billion-parameter model. The 20 questions were also used to improve the system, so these values are optimistic.

---

## Results

20 questions, 4 of them not answerable from the documents. First version against current version:

| Metric | Meaning | First version | Current version |
|---|---|---|---|
| Hit Rate@5 | Correct Rz among the 5 search results | 14 of 16 | 13 of 16 |
| MRR | Mean of 1/rank of the correct Rz, 0 if not found | 0.65 | **0.71** |
| Refusal rate | Unanswerable questions that are refused | 4 of 4 | 4 of 4 |
| Wrong refusals | Answerable questions that are refused | 8 of 16 | **3 of 16** |
| Faithfulness | Answers supported by the cited Rz, checked by hand | | check pending |

Search variants on the same 16 answerable questions, without the language model:

| Search | Hit Rate@5 | MRR |
|---|---|---|
| Keyword (BM25), with title and chapter | 10 of 16 | 0.59 |
| Vector, text only | 14 of 16 | 0.65 |
| **Vector, with title and chapter (in use)** | 13 of 16 | **0.71** |
| Hybrid (Reciprocal Rank Fusion), with title and chapter | 13 of 16 | 0.61 |

*One question changes the hit rate by 6 percentage points. The three variants with vectors are too close to name a clear winner.*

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
| **3. Search** | Embeddings of title, chapter and text with `multilingual-e5-small`, cosine similarity in Chroma, top 5 |
| **4. Answer** | `gemma3:4b` runs locally in Ollama and may only use the sections found |
| **5. Source check** | An answer without a source, or with an Rz that was not found, is rejected in code |
| **6. Operation** | FastAPI with `POST /ask` and `GET /health`, Docker image, optional tracing with Langfuse |
| **7. Validation** | GitHub Actions runs the tests, starts the Docker image and stops if the hit rate of the search falls below 75% |

## Key Findings

**The prompt mattered more than the search.** In the first version, 6 of the 8 wrong refusals happened although the correct Rz had been found. The new prompt adds the chapter to each section, explains that "Oberleitungsorgan" means the board of directors, and asks the model to check each section separately. Wrong refusals fell from 8 to 3.

**More context made the answers worse.** With 10 instead of 5 sections the search finds the correct Rz for all 16 questions, but the small model then refuses 7 of them instead of 3.

**A valid source does not guarantee a correct answer.** Asked which banks need a risk committee, the model says all of them and cites an Rz that was found. Correct is categories 1 to 3. The source check cannot detect this.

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

**Tests and evaluation**

```bash
uv run pytest
uv run python -m eval.compare_search
uv run python -m eval.run_eval
```

The last command needs Ollama and writes the individual answers to `eval/results/`.

**Docker**

After the index has been created. The command is for Docker Desktop, needs a `.env` file. GitHub Actions builds the image and checks that the API starts, but not the answers. On the first question the container downloads the embedding model to `data/huggingface`.

```bash
docker build -t finma-rag .
docker run -p 127.0.0.1:8000:8000 -v "$PWD/data:/app/data" --env-file .env \
  -e OLLAMA_BASE_URL=http://host.docker.internal:11434 finma-rag
```

## Limitations

- The 20 questions served both to improve and to measure the system. A separate set of unseen questions is still missing.
- The questions were drafted with AI support, and two independent AI readers confirmed the margin numbers. A manual review is still pending.
- The source check tests whether the cited Rz was found, not whether it supports the statement. Only the faithfulness metric covers that, and it is checked by hand.
- Footnotes, annexes and cross-references between margin numbers are not used.
- Tracing was tested against a local stand-in, not yet with a real Langfuse project.
- The system runs locally. There is no cloud deployment yet.
- PDFs that are already downloaded are not compared with the FINMA website again.
- There is no login and no rate limit. The API is meant for local use only.
- Private learning project, not a FINMA service and not legal advice. The original texts on finma.ch are authoritative.
