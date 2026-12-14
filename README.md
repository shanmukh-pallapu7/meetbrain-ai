# MeetBrain AI

[![CI](https://github.com/shanmukh-pallapu7/meetbrain-ai/actions/workflows/ci.yml/badge.svg)](https://github.com/shanmukh-pallapu7/meetbrain-ai/actions/workflows/ci.yml)

Turn meeting transcripts into decisions, action items and answers you can trace back to the original words.

**[Try the live demo](https://meetbrain-ai.streamlit.app/)** and choose **Try the recruiter demo** for an isolated sample workspace. Please don't upload confidential transcripts.

## The problem

Weeks after a meeting, it's hard to find what was decided, on what conditions, and who owns the next step. MeetBrain keeps the transcript, report, action status and source excerpts together.

## Features

- Structured reports: summary, decisions, action items, owners, deadlines and open questions
- Questions across past meetings, answered with numbered citations and source excerpts
- Searchable meeting library and action tracking
- Follow-up drafts for review (nothing is sent)
- Works without an API key through a rule-based fallback

## Architecture

```mermaid
flowchart LR
    UI[Streamlit app] --> Auth[Session check]
    API[Optional FastAPI] --> Auth
    Auth --> W[Workflows and quotas]
    W --> LLM[Groq or local rules]
    LLM --> V[Pydantic validation]
    V --> DB[(SQLite)]
    W --> R[Lexical retrieval]
    DB --> R
    R --> A[Answer and excerpts]
```

## Engineering highlights

- **Validated output:** reports must pass Pydantic schemas, with bounded retries on invalid or truncated responses.
- **Lightweight retrieval:** word-count cosine similarity plus query-term coverage, with no vector database or embedding model. With an LLM key the weighting is 65/35; the fallback reverses it to favor coverage.
- **Fallback abstention:** without a key, stop words are ignored and nothing is returned below a relevance threshold (`MEETBRAIN_FALLBACK_MIN_RELEVANCE`, default 0.35).
- **Data isolation:** meetings and retrieval are scoped to an organization ID taken from the session.
- **Authentication:** salted scrypt password hashes and stored token digests.
- **Cost controls:** per day, 5 analyses and 20 questions per account, and 100 LLM calls per deployment (defaults).

**Stack:** Python, Streamlit, Pydantic, SQLite, Groq (`openai/gpt-oss-120b`), Pytest, GitHub Actions. Optional: FastAPI and a Next.js landing page in `web/`.

## Quick start

Requires Python 3.11 or newer (CI uses 3.11).

```bash
git clone https://github.com/shanmukh-pallapu7/meetbrain-ai.git
cd meetbrain-ai
python -m venv .venv
source .venv/bin/activate      # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
streamlit run streamlit_app.py
```

Open the URL printed by Streamlit, normally `http://localhost:8501`. Signup, login,
logout, demo sessions, and all meeting workflows run in the Streamlit process; no
FastAPI or Docker service is needed. Without an LLM key, analysis and Q&A use the
built-in deterministic fallback.

Optional API:

```bash
pip install -e ".[api]"
uvicorn app.main:app --reload --port 8000
```

## Tests

```bash
pip install -e ".[dev,api]"
pytest -q
```

The suite has 83 tests covering schema validation and retries, API authorization, usage limits, Streamlit flows, citations and fallback retrieval. Provider responses are simulated, so live Groq behavior is not covered.

## Limitations

- Retrieval matches words, not meaning, so paraphrased questions can miss.
- Without an API key, Q&A returns the best-matching transcript passage rather than a composed answer. It can miss reworded questions or return a passage that doesn't settle the question.
- Answer accuracy has not been measured. `evaluation/dataset.jsonl` is a small starter set.
- SQLite on Streamlit Community Cloud is not durable: accounts, history and usage counters can reset.
- Not intended for confidential or business-critical data.

## Roadmap

- Better handling of reworded questions in the fallback
- Embedding-based search
- Scored evaluation on labeled transcripts

## Project docs

See [PRD.md](PRD.md) for implemented and planned scope.
