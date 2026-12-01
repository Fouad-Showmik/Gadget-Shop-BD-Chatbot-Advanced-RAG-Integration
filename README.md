# Gadget Shop BD — AI Customer Support Chatbot

An AI-powered customer support chatbot for **Gadget Shop BD**. It answers questions about shop policies and customer-support procedures by retrieving relevant passages from a collection of policy PDFs and generating a grounded response.

The project is built with **FastAPI**, **OpenAI**, **Qdrant**, **Upstash Redis**, and optional **Cohere reranking**. The frontend is implemented with vanilla HTML, CSS, and JavaScript.

> **Demo-data notice:** The 15 policy PDFs included in this repository form a synthetic sample corpus. Their conditions, timeframes, and procedures are illustrative test data, not approved or confirmed Gadget Shop BD commitments. Replace them with reviewed, approved policies before using the chatbot for real customer support.

## Preview

<p align="center">
  <img src="preview_docs/preview.png" alt="Gadget Shop BD chatbot interface preview" width="900">
</p>

## Features

- **Policy-focused assistant:** Handles questions about returns, refunds, exchanges, warranties, repairs, delivery, damaged or defective products, complaints, and related customer-support procedures.
- **PDF-based knowledge base:** Uses 15 structured sample policy PDFs and a JSON manifest containing document metadata and SHA-256 checksums.
- **Structural PDF chunking:** Extracts PDF text, detects H1/H2 headings, preserves section context, and splits oversized content within a configurable token limit.
- **OpenAI embeddings:** Uses `text-embedding-3-small` to create document and query embeddings.
- **Hybrid retrieval:** Searches Qdrant using dense-vector similarity and BM25 full-text search, then combines rankings with Reciprocal Rank Fusion (RRF).
- **Optional Cohere reranking:** Uses `rerank-v5.0-fast` to reorder retrieved candidates by relevance to the customer's question.
- **Streaming responses:** Uses the OpenAI Responses API and Server-Sent Events (SSE) to stream answer text to the browser.
- **Anonymous conversation sessions:** Stores recent conversation history in Upstash Redis without requiring customer accounts.
- **Session and request controls:** Uses HTTP-only session cookies, sliding conversation history, session expiry, and rate limits.
- **Retrieval diagnostics:** Includes test scripts for PDF chunking, Qdrant, Cohere, Redis, rate limiting, and candidate-pool evaluation.

## How it works

### 1. Document ingestion

1. The ingestion script reads the document list from `data/documents/manifest.json`.
2. Each PDF's SHA-256 checksum is verified against the manifest.
3. PyMuPDF extracts text in page batches. The extractor uses PDF bookmarks where available and formatting/heading patterns to identify H1 and H2 headings.
4. The structural chunker groups content by section and paragraph. Oversized paragraphs are split at sentence and clause boundaries, with token-level splitting as a fallback.
5. OpenAI generates embeddings for the chunks.
6. The chunks, embeddings, and metadata are uploaded to the Qdrant collection.

The ingestion process checks whether the same document version is already indexed. When a changed version is successfully uploaded, older versions of that document are removed.

### 2. Retrieval and answer generation

1. The customer submits a question through the chat interface.
2. FastAPI retrieves the conversation history from Redis.
3. OpenAI creates an embedding for the question.
4. Qdrant performs dense-vector search and BM25 full-text search. RRF combines the two ranked result lists into a hybrid candidate list.
5. If `COHERE_API_KEY` is configured, Cohere reranks the candidates. If Cohere is not configured or reranking fails, the service falls back to the original Qdrant order.
6. The configured number of top chunks is added to the model context along with the system prompt and conversation history.
7. The OpenAI Responses API generates the answer as a stream. FastAPI forwards the answer to the browser using SSE.
8. Once generation completes, the assistant response is saved to Redis.

```mermaid
flowchart TB
    subgraph INDEXING["01 · DOCUMENT INGESTION (OFFLINE)"]
        direction LR
        PDF["15 policy PDFs<br/>+ manifest.json"] --> EXTRACT["PyMuPDF extraction<br/>page-batched text"]
        EXTRACT --> CHUNK["Structural chunking<br/>H1 / H2 + page metadata"]
        CHUNK --> DOC_EMBED["OpenAI embeddings<br/>text-embedding-3-small"]
        DOC_EMBED --> QDRANT[("Qdrant knowledge collection<br/>Dense vectors + BM25 index")]
    end

    subgraph REQUEST["02 · CUSTOMER REQUEST & SESSION"]
        direction LR
        CUSTOMER["Customer question"] --> UI["Browser chat UI<br/>Fetch API + SSE reader"]
        UI --> API["FastAPI endpoint<br/>POST /api/chat/stream"]
        API --> CHAT["ChatService<br/>Request orchestration"]
    end

    subgraph RETRIEVAL["03 · HYBRID RETRIEVAL & RERANKING"]
        direction LR
        QUERY_EMBED["Query embedding<br/>text-embedding-3-small"]
        DENSE["Dense vector search"]
        BM25["BM25 full-text search"]
        RRF["Reciprocal Rank Fusion<br/>RRF candidate ranking"]
        COHERE_CHECK{"Cohere configured?"}
        COHERE["Cohere reranking<br/>rerank-v5.0-fast"]
        FALLBACK["Keep Qdrant RRF order"]
        CONTEXT["Final context<br/>Top 7 chunks"]

        QUERY_EMBED --> DENSE
        QUERY_EMBED --> BM25
        DENSE --> RRF
        BM25 --> RRF
        RRF --> COHERE_CHECK
        COHERE_CHECK -->|Yes| COHERE
        COHERE --> CONTEXT
        COHERE_CHECK -->|No / error| FALLBACK
        FALLBACK --> CONTEXT
    end

    subgraph GENERATION["04 · ANSWER GENERATION & STREAMING"]
        direction LR
        PROMPT["Prompt assembly<br/>System prompt + conversation history + retrieved context"]
        LLM["LLMClient<br/>OpenAI Responses API · streaming"]
        DELTAS["Streamed text deltas"]
        SSE["FastAPI StreamingResponse<br/>sources · delta · done · error"]

        PROMPT --> LLM --> DELTAS --> SSE
    end

    SYSTEM_PROMPT["prompts/gadget_shop.md"]
    REDIS[("Upstash Redis<br/>Anonymous sessions · history · rate limits")]

    QDRANT --> DENSE
    QDRANT --> BM25
    CHAT --> QUERY_EMBED
    CONTEXT --> PROMPT
    SYSTEM_PROMPT --> PROMPT
    CHAT <-->|Read / persist messages| REDIS
    API -->|Validate session and rate limits| REDIS
    REDIS -->|Previous messages| PROMPT
    SSE --> UI

    classDef source fill:#EFF6FF,stroke:#3B82F6,color:#172554,stroke-width:1.5px;
    classDef process fill:#F8FAFC,stroke:#64748B,color:#0F172A,stroke-width:1.3px;
    classDef retrieval fill:#ECFDF5,stroke:#059669,color:#064E3B,stroke-width:1.5px;
    classDef decision fill:#FFF7ED,stroke:#EA580C,color:#7C2D12,stroke-width:1.5px;
    classDef storage fill:#F5F3FF,stroke:#7C3AED,color:#3B0764,stroke-width:1.5px;
    classDef delivery fill:#ECFEFF,stroke:#0891B2,color:#164E63,stroke-width:1.5px;
    classDef model fill:#EEF2FF,stroke:#4F46E5,color:#312E81,stroke-width:1.5px;

    class PDF,SYSTEM_PROMPT,CUSTOMER source;
    class EXTRACT,CHUNK,API,CHAT,QUERY_EMBED,PROMPT process;
    class DOC_EMBED,DENSE,BM25,RRF,COHERE retrieval;
    class COHERE_CHECK decision;
    class QDRANT,REDIS storage;
    class UI,CONTEXT,DELTAS,SSE,FALLBACK delivery;
    class LLM model;

    style INDEXING fill:#F8FAFC,stroke:#CBD5E1,stroke-width:1.2px;
    style REQUEST fill:#F8FAFC,stroke:#CBD5E1,stroke-width:1.2px;
    style RETRIEVAL fill:#F0FDF4,stroke:#A7F3D0,stroke-width:1.2px;
    style GENERATION fill:#EFF6FF,stroke:#BFDBFE,stroke-width:1.2px;
```



## Technology stack

| Component | Technology | Purpose |
|---|---|---|
| Backend API | FastAPI | HTTP endpoints and streaming responses |
| LLM | OpenAI Responses API | Customer-support answer generation |
| Embeddings | OpenAI `text-embedding-3-small` | Document and query embeddings |
| Vector database | Qdrant Cloud | Dense-vector storage and hybrid retrieval |
| Lexical retrieval | Qdrant BM25 full-text index | Keyword-oriented retrieval |
| Rank fusion | Reciprocal Rank Fusion (RRF) | Combines dense and BM25 rankings |
| Reranking | Cohere `rerank-v5.0-fast` (optional) | Reorders retrieved candidates |
| Session and rate-limit store | Upstash Redis | Anonymous sessions, history, and rate limits |
| PDF processing | PyMuPDF | PDF text extraction |
| Token handling | `tiktoken` | Chunk token counting and splitting |
| Frontend | HTML, CSS, vanilla JavaScript | Chat interface and SSE consumption |

## Repository structure

```text
Gadget Shop BD Chatbot/
├── app/
│   ├── api/
│   │   └── routes/
│   │       └── chat.py
│   ├── clients/
│   │   ├── embedding_client.py
│   │   ├── llm_client.py
│   │   ├── qdrant_client.py
│   │   └── redis_client.py
│   ├── core/
│   │   └── config.py
│   ├── schemas/
│   │   └── chat.py
│   ├── scripts/
│   │   └── ingest_documents.py
│   ├── services/
│   │   ├── chat_service.py
│   │   ├── ingestion_service.py
│   │   ├── pdf_extractor.py
│   │   ├── rate_limiter.py
│   │   ├── retrieval_service.py
│   │   ├── session_store.py
│   │   └── structural_chunker.py
│   ├── static/
│   │   ├── assets/
│   │   ├── css/
│   │   ├── js/
│   │   └── index.html
│   └── main.py
├── data/
│   └── documents/
│       ├── manifest.json
│       └── 15 policy PDF files
├── prompts/
│   └── gadget_shop.md
├── test_candidate_pool.py
├── test_cohere.py
├── test_pdf_chunking.py
├── test_qdrant.py
├── test_rate_limiter.py
├── test_redis.py
├── test_retrieval.py
├── requirements.txt
├── .gitignore
└── README.md
```

## Requirements

- Python **3.10 or later** (Python 3.12 is suitable).
- An OpenAI API key with access to the configured chat and embedding models.
- A Qdrant Cloud cluster and API key.
- An Upstash Redis database with REST URL and token.
- A Cohere API key for reranking. Cohere is optional; without it, retrieval uses Qdrant's RRF ranking.

## Setup

Run the commands from the repository root directory.

### 1. Clone the repository

```bash
git clone <your-repository-url>
cd "Gadget Shop BD Chatbot"
```

Replace `<your-repository-url>` with the URL of your GitHub repository.

### 2. Create and activate a virtual environment

**Windows PowerShell**

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
```

**macOS / Linux**

```bash
python3 -m venv .venv
source .venv/bin/activate
```

### 3. Install dependencies

```bash
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### 4. Configure environment variables

Create a `.env` file in the repository root. Add your own credentials and configuration values. Do not commit this file or share its contents.

```dotenv
# OpenAI
OPENAI_API_KEY=your_openai_api_key
OPENAI_MODEL=gpt-4.1-mini

# Embeddings
EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_DIMENSIONS=1536

# Qdrant Cloud
QDRANT_URL=your_qdrant_cluster_url
QDRANT_API_KEY=your_qdrant_api_key
QDRANT_COLLECTION=gadget_shop_knowledge

# Upstash Redis REST
UPSTASH_REDIS_REST_URL=your_upstash_redis_rest_url
UPSTASH_REDIS_REST_TOKEN=your_upstash_redis_rest_token

# Cohere reranking (optional)
COHERE_API_KEY=your_cohere_api_key
COHERE_RERANK_MODEL=rerank-v5.0-fast

# Anonymous sessions
SESSION_COOKIE_NAME=gadget_shop_session
SESSION_IDLE_TTL=7200
SESSION_MAX_LIFETIME=86400
SESSION_COOKIE_SECURE=false
MAX_HISTORY_MESSAGES=12

# Document processing
DOCUMENTS_DIR=data/documents
MANIFEST_FILE=data/documents/manifest.json
PDF_PAGE_BATCH_SIZE=10
EMBEDDING_BATCH_SIZE=64
MAX_CHUNK_TOKENS=1200
TOKEN_FALLBACK_OVERLAP=50

# Retrieval
RETRIEVAL_CANDIDATES=20
FINAL_CONTEXT_CHUNKS=7
```

The OpenAI, Qdrant, and Upstash credentials are required. `COHERE_API_KEY` is optional. To disable Cohere reranking, leave it blank; the retrieval service will use the Qdrant candidate order. Restart the application after changing environment variables because the clients are initialized when the application modules are loaded.

The current code defaults `FINAL_CONTEXT_CHUNKS` to `5` when the variable is omitted. The example sets it to `7` to match the project's recent retrieval-evaluation configuration. `RETRIEVAL_CANDIDATES` defaults to `20`.

The system prompt is loaded from `prompts/gadget_shop.md` using a path resolved from the project location. No `SYSTEM_PROMPT_PATH` entry is required for the default setup.

### 5. Ingest the policy documents

The PDFs and `manifest.json` must be present under `data/documents/`.

```bash
python -m app.scripts.ingest_documents
```

The script creates the Qdrant collection and required payload indexes if needed, validates each PDF's SHA-256 checksum, extracts and chunks the content, generates embeddings, and uploads the resulting points.

The ingestion report shows how many documents were newly indexed, already indexed, missing, or failed. Run ingestion again after changing a PDF or its manifest metadata. Make sure the manifest SHA-256 value matches the updated PDF.

### 6. Start the application

```bash
uvicorn app.main:app --reload
```

Open the following URLs in your browser:

- Chat interface: `http://127.0.0.1:8000/`
- API documentation: `http://127.0.0.1:8000/docs`
- Health endpoint: `http://127.0.0.1:8000/health`

At startup, the application checks the Redis connection and ensures that the Qdrant collection and payload indexes exist.

## API endpoints

| Method | Endpoint | Description |
|---|---|---|
| `GET` | `/` | Serves the chat frontend |
| `GET` | `/health` | Returns application health status |
| `POST` | `/api/session` | Creates or reuses an anonymous session and sets an HTTP-only cookie |
| `POST` | `/api/chat/stream` | Accepts a customer message and streams the response using SSE |
| `DELETE` | `/api/chat/reset` | Clears the current session's conversation history |

### Chat request

`POST /api/chat/stream` accepts a JSON request body:

```json
{
  "message": "How long does a refund take?"
}
```

The message must contain between 1 and 2,000 characters. A valid anonymous session cookie is required. The frontend initializes the session before sending chat messages.

### Server-Sent Events

The streaming endpoint sends these event types:

| Event | Payload purpose |
|---|---|
| `sources` | Retrieved document IDs, titles, sections, pages, and sample-corpus indicator |
| `delta` | A text fragment from the generated answer |
| `done` | Signals successful completion |
| `error` | Sends a user-safe error message |

The browser frontend reads the stream with the Fetch API and processes the named events.

## Conversation sessions and rate limits

- Sessions are anonymous; customers do not create accounts or sign in.
- The browser receives an HTTP-only cookie named `gadget_shop_session` by default.
- Redis keys use a SHA-256 hash of the session token rather than the raw token.
- Conversation history keeps the latest **12 messages** by default. This is a sliding window of messages, not 12 complete exchanges.
- The idle session TTL is **2 hours** by default, with a maximum session lifetime of **24 hours**.
- Rate limits in the current API route are **10 requests per minute per session**, **100 requests per day per session**, and **40 requests per minute per client IP**.
- The IP limit uses the address visible to the application. When deploying behind a reverse proxy, configure trusted proxy handling so client IPs are interpreted correctly.

## Tests and diagnostics

The repository contains standalone test scripts. They are intended to be run individually from the repository root and use the services configured in `.env` where applicable.

| Command | What it checks |
|---|---|
| `python test_redis.py` | Upstash Redis connectivity and basic key operations |
| `python test_rate_limiter.py` | Redis-backed request rate limiting |
| `python test_cohere.py` | Cohere reranking with a small example query and documents |
| `python test_pdf_chunking.py` | PDF extraction, heading detection, structural chunks, page metadata, and token limits |
| `python test_qdrant.py` | Qdrant collection, payload indexes, point insertion, hybrid search, version handling, and cleanup |
| `python test_retrieval.py` | End-to-end retrieval and reranking for a set of sample customer questions |
| `python test_candidate_pool.py` | Initial Qdrant candidates, Cohere reranked order, and final context chunks for diagnostic queries |

The Qdrant, Redis, OpenAI, and Cohere tests require valid external credentials and may create temporary test data. `test_qdrant.py` cleans up its own test records. Run these scripts against a development environment, not a production knowledge base.

For retrieval evaluation, inspect all three stages in `test_candidate_pool.py`:

1. **Initial Qdrant candidates:** Are the relevant policy sections present in the candidate pool?
2. **Cohere reranked candidates:** Does Cohere move the most relevant sections higher?
3. **Final context:** Do the selected chunks contain enough evidence for the LLM to answer accurately?

RRF scores and Cohere relevance scores come from different scoring systems; compare ranking and document relevance rather than comparing the score values directly. A reranker cannot recover a relevant section that was not retrieved in the initial candidate pool.

## Configuration reference

The following are the main settings defined in `app/core/config.py`.

| Setting | Default | Description |
|---|---:|---|
| `OPENAI_MODEL` | `gpt-4.1-mini` | Model used to generate chat responses |
| `EMBEDDING_MODEL` | `text-embedding-3-small` | Embedding model |
| `EMBEDDING_DIMENSIONS` | `1536` | Embedding vector dimensions |
| `QDRANT_COLLECTION` | `gadget_shop_knowledge` | Qdrant collection name |
| `COHERE_RERANK_MODEL` | `rerank-v5.0-fast` | Cohere reranking model |
| `SESSION_IDLE_TTL` | `7200` | Session idle lifetime in seconds |
| `SESSION_MAX_LIFETIME` | `86400` | Maximum session lifetime in seconds |
| `MAX_HISTORY_MESSAGES` | `12` | Maximum messages retained in conversation history |
| `PDF_PAGE_BATCH_SIZE` | `10` | PDF pages processed per batch |
| `EMBEDDING_BATCH_SIZE` | `64` | Text chunks sent per embedding request |
| `MAX_CHUNK_TOKENS` | `1200` | Maximum structural chunk token budget |
| `TOKEN_FALLBACK_OVERLAP` | `50` | Token overlap used only for oversized token-level fallback splits |
| `RETRIEVAL_CANDIDATES` | `20` | Number of hybrid candidates requested from Qdrant |
| `FINAL_CONTEXT_CHUNKS` | `5` | Number of chunks passed to the LLM by default |

## Project limitations

- The included policies are synthetic examples for demonstrating document ingestion, structural chunking, hybrid retrieval, reranking, and grounded answer generation. They are not real shop commitments.
- The chatbot explains policy documents; it does **not** look up individual orders, access customer accounts, inspect live inventory, create complaint records, process returns, initiate refunds, or perform transactions.
- Retrieval quality depends on the content and structure of the source documents. Missing or ambiguous policy clauses cannot be fixed by reranking alone.
- Cohere reranking is optional. Without it, the chatbot uses the Qdrant hybrid-search order.
- The test scripts are diagnostic scripts, not a full automated `pytest` suite.

## Security and deployment notes

- Keep `.env` out of version control. Never commit OpenAI, Qdrant, Upstash, or Cohere credentials.
- Use HTTPS in production and set `SESSION_COOKIE_SECURE=true` so the session cookie is only sent over secure connections.
- Use separate development and production credentials and databases.
- Apply trusted-proxy configuration when deploying behind a reverse proxy, particularly because the API applies an IP-based rate limit.
- Replace the synthetic PDF corpus with approved policy documents before presenting the chatbot as an official customer-support channel.

## License

This project is licensed under the [MIT License](License.md).

Copyright (c) 2026 Mutasim Fouad Showmik.