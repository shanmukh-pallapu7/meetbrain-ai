# MeetBrain AI

MeetBrain AI turns meeting transcripts into structured summaries, decisions,
action items, open questions, source-grounded answers, and follow-up drafts.
The Streamlit app runs the workflows directly in one process. FastAPI remains an
optional API adapter.

## What is implemented

- Streamlit meeting analysis with Pydantic-validated reports
- Optional Groq/OpenAI-compatible LLM calls and a deterministic no-key fallback
- SQLite account, meeting, action-item, trace, and usage storage
- Account-scoped meeting access, historical retrieval, action items, and drafts
- Hybrid lexical RAG using sparse word-count vectors and keyword overlap, citations,
  and abstention when no evidence is found
- Per-account daily limits: 5 meeting analyses and 20 RAG questions by default
- Deployment-wide daily limit: 100 actual LLM calls, including extraction retries
- Separate recruiter demo workspaces with non-confidential sample meeting data
- Follow-up draft generation; external email sending is not enabled

The current implementation does **not** include LangGraph, transformer embeddings,
ChromaDB, or semantic-vector search. The existing lexical RAG is retained; no model
download or embedding initialization is required.

## Local setup

Use Python 3.11 (also selected by CI):

```bash
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
streamlit run streamlit_app.py
```

Open the URL printed by Streamlit, normally `http://localhost:8501`. Signup, login,
logout, demo sessions, and all meeting workflows run in the Streamlit process; no
FastAPI or Docker service is needed. Without an LLM key, analysis and Q&A use the
built-in deterministic fallback.

### Optional API and Next.js site

FastAPI remains available for clients that need an HTTP API:

```bash
python -m pip install -e '.[api]'
uvicorn app.main:app --reload --port 8000
```

The Next.js landing page remains in `web/` and is a separate application. Its existing
account/login handoff uses the optional API; Streamlit consumes the one-time launch
token directly from the shared account database. For this handoff, the API, Next.js
app, and Streamlit app must use the same SQLite database. The Streamlit UI has its
own signup/login flows and does not rely on the Next.js app.

For development and tests:

```bash
python -m pip install -e '.[dev,api]'
pytest -q
```

## Configuration and usage controls

Local settings are read from `.env` or environment variables. `.env.example` contains
the supported setting names and defaults. The Streamlit app accepts the same
`MEETBRAIN_*` settings from Streamlit secrets.

An LLM key is optional. To enable provider-backed analysis, Q&A, and drafts, set:

```toml
MEETBRAIN_LLM_API_KEY = "your-provider-key"
MEETBRAIN_LLM_BASE_URL = "https://api.groq.com/openai/v1"
MEETBRAIN_LLM_MODEL = "openai/gpt-oss-120b"
MEETBRAIN_LLM_MAX_COMPLETION_TOKENS = 4096
```

Never commit a real key. Provider pricing and free-tier terms are controlled by the
provider; the application limits requests but cannot guarantee that a provider key
will incur zero charges.

Configured Groq models that support strict structured outputs use JSON Schema
generated from the Pydantic extraction models. Other models use JSON mode with the
same generated schema and bounded corrective retries. Completion metadata is logged
without transcripts, response bodies, or credentials.

Default configurable limits:

| Setting | Default |
| --- | ---: |
| `MEETBRAIN_MAX_TRANSCRIPT_CHARS` | 50,000 |
| `MEETBRAIN_MAX_QUERY_CHARS` | 2,000 |
| `MEETBRAIN_LLM_MAX_COMPLETION_TOKENS` | 4,096 initial; up to 16,384 on truncation |
| `MEETBRAIN_MAX_DAILY_MEETING_ANALYSES` | 5 per account |
| `MEETBRAIN_MAX_DAILY_RAG_QUESTIONS` | 20 per account |
| `MEETBRAIN_MAX_DAILY_LLM_CALLS` | 100 per deployment |
| `MEETBRAIN_MAX_DAILY_DEMO_SESSIONS` | 50 per deployment |

LLM calls are counted immediately before each provider request, including internal
structured-output retries. Account limits and deployment usage are stored in SQLite.
The recruiter demo provisions a separate tenant for each session; its sample meeting
is illustrative and contains no private user data.

## Streamlit Community Cloud

The deployment entrypoint is `streamlit_app.py`; use Python 3.11. No Docker image,
FastAPI server, Next.js service, vector database, or embedding model is required.

1. Ensure local secrets, private data, virtual environments, and generated files are
   ignored by Git. In particular, keep `.env`, `.streamlit/secrets.toml`, `data/`,
   and virtualenv directories out of the repository.
2. Push the repository to a GitHub repository yourself. Do not include real API keys
   or the local `data/meetbrain.db`.
3. In Streamlit Community Cloud, create an app from that repository and branch.
4. Set **Main file path** to `streamlit_app.py` and **Python version** to `3.11`.
5. In the app's **Settings → Secrets**, add the LLM settings above if provider-backed
   workflows are wanted. Without them the app runs with deterministic fallback.
   For an ephemeral database path, you may also set
   `MEETBRAIN_DB_PATH = "/tmp/meetbrain.db"`.
6. Deploy and verify signup, the recruiter demo, and workflow limits before sharing
   the app URL.

No deployment or paid service is provisioned by this project.

### Persistence, privacy, and zero-cost expectations

The current database backend is local SQLite. Streamlit Community Cloud's app
filesystem is not durable storage: an app restart, rebuild, or redeploy can remove
SQLite accounts, sessions, meeting history, and usage counters. Daily limits can
therefore reset when the database is reset. Do not use this deployment for
confidential or business-critical meeting data, and do not treat it as persistent
account hosting.

Each registered account and each recruiter demo session receives a separate
organization ID; every read, retrieval, update, and delete is scoped to that ID.
This tenant isolation does not make ephemeral SQLite durable. For persistent
multi-user operation, a free-tier managed PostgreSQL service such as Supabase is a
possible future option, subject to its current quotas, inactivity policies, and
terms. No database migration or external service integration is included. The current
lexical RAG does not require a separate vector database; a future semantic RAG
implementation could evaluate PostgreSQL with `pgvector`.

The `MEETBRAIN_DB_BACKEND` setting and storage protocol are extension points, but only
SQLite is implemented. Selecting another backend fails explicitly rather than
silently falling back.

## Preserved project assets

- `web/`: optional Next.js landing page and its existing API-based account flow
- `tests/`: API and direct workflow tests
- `evaluation/dataset.jsonl`: retrieval evaluation cases
- `PRD.md`: product requirements, with implemented and planned scope distinguished

