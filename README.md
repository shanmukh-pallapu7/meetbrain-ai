# MeetBrain AI

MeetBrain AI turns meeting transcripts into structured summaries, decisions,
action items, open questions, source-grounded answers, and follow-up drafts.
The Streamlit app runs the workflows directly in one process. FastAPI remains an
optional API adapter.

[Open the public MeetBrain AI app](https://meetbrain-ai.streamlit.app/). Choose **Try the recruiter demo** for an isolated sample workspace. Use synthetic or non-confidential transcripts.

A decision and its conditions can be hard to find weeks after a meeting. MeetBrain keeps the transcript, report, action status and source excerpts together so a reader can check what was actually agreed before following up.

## What is implemented

- Streamlit meeting analysis with Pydantic-validated reports
- Responsive public landing, sign-in/sign-up, and isolated recruiter-demo flows
- Workspace overview, searchable meeting library, readable reports, action tracking,
  evidence-linked historical Q&A, and reviewable follow-up drafts
- Optional Groq/OpenAI-compatible LLM calls and a deterministic no-key fallback
- SQLite account, meeting, action-item, trace, and usage storage
- Account-scoped meeting access, historical retrieval, action items, and drafts
- Hybrid lexical RAG using sparse word-count vectors and keyword overlap, citations,
  and abstention when no evidence is found
- Per-account daily limits: 5 meeting analyses and 20 RAG questions by default
- Deployment-wide daily limit: 100 actual LLM calls, including extraction retries
- Separate recruiter demo workspaces with non-confidential sample meeting data
- Follow-up draft generation; external email sending is not enabled

## How a meeting becomes a searchable record

```mermaid
flowchart LR
    UI[Streamlit workspace] --> Auth[Validate session]
    API[Optional FastAPI adapter] --> Auth
    Auth --> W[Organization-scoped workflows and quotas]
    W --> Analyze[Analyze transcript]
    Analyze --> AI[Optional Groq extraction or local rules]
    AI --> Report[Validated report]
    Report --> DB[(SQLite reports, actions and chunks)]
    W --> Search[Retrieve authorized chunks]
    DB --> Search
    Search --> Answer[Answer and source excerpts]
    DB --> Draft[Follow-up draft for review]
```

1. The authenticated session supplies the organization ID. Analysis checks transcript size and reserves an account analysis before extracting the report.
2. On the configured Groq strict-output model, the service requests a JSON Schema generated from the Pydantic extraction models. The response must validate before the workflow stores the report. Unknown owners and deadlines are nullable. Decision conditions and supporting evidence travel with the record. Invalid JSON, schema failures and truncation have bounded retries. Exhausted retries surface an error.
3. SQLite stores the meeting and transcript chunks together. Retrieval ranks up to five authorized chunks using a weighted combination of word-count cosine similarity and query-term overlap. The answer view exposes the actual meeting titles and excerpts. When no matching chunks exist, it abstains.
4. With an empty provider key, analysis uses conservative rules, questions return matching source text, and follow-ups use a template. These paths are useful for a free demonstration. Their coverage and output differ from model inference. A report is an aid to reviewing the original words, and lexical overlap alone cannot establish that a passage answers a question.

## Authentication and isolation

Passwords use salted scrypt hashes. SQLite stores digests of bearer and launch tokens. One-time sign-in links expire after 60 seconds. Logout revokes the session and clears private UI state. Meetings, retrieval, status updates, deletions and drafts use the organization from the session. Each recruiter demo receives its own organization and seeded record.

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
token directly from the shared account database. For this handoff, the API and Streamlit app must use the same SQLite database. The Streamlit UI has its
own signup/login flows and does not rely on the Next.js app.

For development and tests:

```bash
python -m pip install -e '.[dev,api]'
pytest -q
```

The release check on Python 3.11.16 passed **62 tests**, including strict-schema and retry fixtures, API authorization, limits, Streamlit flows, replay and expiry, and fallback regressions. The installed Starlette test client emitted one httpx deprecation warning. Tests use temporary SQLite databases and simulated provider responses. Live Groq verification was skipped because sufficient free account quota could not be confirmed.

## Configuration and usage controls

Local settings are read from `.env` or environment variables. `.env.example` contains
the common setting names and defaults. Streamlit reads database, model and quota settings from its Secrets panel as well. Environment variables take precedence. Use `MEETBRAIN_DB_BACKEND=sqlite` and set `MEETBRAIN_DB_PATH` to the database file (default `data/meetbrain.db`). For the optional API keep `MEETBRAIN_REQUIRE_AUTH=true` in any shared deployment. The shared-token setting is for legacy trusted development clients.

An LLM key is optional. To enable provider-backed analysis, Q&A, and drafts, supply the key privately as `MEETBRAIN_LLM_API_KEY`. Example model settings:

```toml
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

[Community Cloud deployment guide](https://docs.streamlit.io/deploy/streamlit-community-cloud/deploy-your-app/deploy)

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

The `MEETBRAIN_DB_BACKEND` setting and storage protocol are extension points, but only
SQLite is implemented. Selecting another backend fails explicitly rather than
silently falling back.

## Preserved project assets

- `web/`: optional Next.js landing page and its existing API-based account flow
- `tests/`: API and direct workflow tests
- `evaluation/dataset.jsonl`: retrieval evaluation cases
- `PRD.md`: product requirements, with implemented and planned scope distinguished

