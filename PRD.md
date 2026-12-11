MeetBrain AI
Product Requirements Document
Attribute	Details
Product name	MeetBrain AI
Version	2.0
Product owner	Shanmukh Sai Varun Pallapu
Product category	Enterprise Generative AI / Meeting Intelligence
Target users	Organizations, project managers, engineering teams
Status	Streamlit MVP implemented; production enhancements proposed
Date	December 11, 2026

1. Executive Summary

MeetBrain AI is an intelligent meeting management platform that converts unstructured meeting conversations into structured, actionable and searchable organizational knowledge.

The product vision includes Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), agentic workflows and semantic search. The current MVP implements Streamlit workflows, Pydantic report validation, optional LLM calls, SQLite storage, and lexical/hybrid retrieval; it does not yet implement LangGraph orchestration or dense semantic embeddings.

The long-term objective is to build an enterprise-grade meeting intelligence platform that goes beyond summarization and actively assists organizations in executing decisions made during meetings.

### Current implementation snapshot

- `streamlit_app.py` is the standalone UI and invokes shared Python workflows directly.
- FastAPI remains an optional HTTP API adapter; Streamlit does not require it to run.
- Accounts, sessions, meetings, usage counters, action items, and traces use local SQLite.
- Account workspaces are tenant-scoped. Recruiter demo sessions use separate tenants and illustrative sample data.
- Retrieval uses sparse token-count vectors with keyword overlap, not transformer embeddings, ChromaDB, or another vector database.
- Groq/OpenAI-compatible generation is optional; deterministic fallbacks work without an LLM key.
- Per-account defaults are 5 meeting analyses and 20 RAG questions per UTC day. The deployment defaults to 100 LLM calls and 50 recruiter demo sessions per UTC day. Every provider call, including internal retries, counts toward the LLM limit.
- Streamlit Community Cloud's local filesystem is ephemeral; SQLite account, meeting, and usage persistence is not guaranteed across restarts or redeploys.

These are implemented-scope notes, not claims of production-grade availability or durability.

2. Problem Statement

Organizations conduct numerous meetings every day, but valuable information is frequently lost within transcripts, emails and disconnected documentation systems.

Key problems include:

- Employees spend significant time preparing meeting minutes.
- Action items and deadlines are frequently missed.
- Historical decisions are difficult to retrieve.
- Teams repeatedly discuss previously resolved questions.
- Meeting summaries may omit important conditions and dependencies.
- Managers lack centralized visibility into team commitments.
- Traditional AI summarization tools may generate unsupported information.
- Organizational knowledge is fragmented across multiple platforms.

3. Product Vision

Build a reliable AI-powered organizational memory that understands meetings, preserves decisions, tracks commitments and helps teams convert conversations into execution.

4. Product Objectives

- Automate meeting documentation.
- Extract accurate action items, owners and deadlines.
- Enable conversational access to historical meeting knowledge.
- Provide source-grounded answers with evidence.
- Automate follow-up communications.
- Integrate with enterprise productivity platforms.
- Ensure security, observability and scalability.
- Minimize hallucinations and unsupported conclusions.

5. Target Users
User	Primary requirement
Project managers	Track deadlines, commitments and dependencies
Engineering managers	Retrieve technical decisions and blockers
Developers	Understand assigned tasks and requirements
Business analysts	Extract requirements and stakeholder decisions
Executives	Access consolidated meeting insights
HR teams	Maintain meeting documentation
Operations teams	Track incidents and follow-up actions

6. User Stories

- As a project manager, I want to upload meeting transcripts and automatically generate meeting minutes.
- As a developer, I want to identify my assigned tasks and deadlines.
- As an engineering manager, I want to understand why a technical decision was made.
- As a team member, I want to ask questions across historical meetings.
- As a manager, I want to identify unresolved action items.
- As a stakeholder, I want answers supported by original transcript evidence.
- As an administrator, I want to control access to confidential meeting information.
- As a team lead, I want to generate follow-up emails and create tasks after approval.

7. Product Scope

Phase 1 — Core MVP (implemented subset)

- Text-based transcript ingestion
- AI-generated meeting summaries
- Key decision extraction
- Action item extraction
- Owner and deadline identification
- Open question extraction
- Follow-up email generation
- Pydantic structured output validation
- SQLite meeting storage (local and ephemeral on Streamlit Community Cloud)
- Historical meeting question answering
- Streamlit interface with native signup, login, logout, and recruiter demo
- Optional FastAPI adapter
- Basic account-scoped tenant isolation and configurable usage limits

Phase 2 — Production-grade RAG (partially implemented; remaining work planned)

- Transcript chunking and metadata-scoped retrieval (implemented)
- Lexical hybrid retrieval with sparse word-count vectors (implemented)
- PDF and DOCX ingestion (planned)
- Dense semantic embeddings, vector database, and cross-encoder reranking (planned)
- Source citations and abstention when evidence is missing (implemented)
- Retrieval evaluation
- Hallucination detection
- Query classification
- FastAPI API adapter and account authentication/authorization (implemented; production hardening planned)

Phase 3 — Agentic AI

- Multi-agent orchestration
- Dynamic tool selection
- Cross-meeting reasoning
- Persistent workflow state
- Human-in-the-loop approval
- Action item status management (implemented)
- Automated follow-up workflows
- Gmail integration
- Google Calendar integration
- Jira and Slack integration
- MCP-compatible tools

Phase 4 — Enterprise Platform

- Audio transcription
- Speaker diarization
- Multilingual meeting support
- Real-time meeting processing
- Organizational knowledge graph
- Enterprise-grade tenancy and access controls
- Enterprise analytics
- Cloud deployment and autoscaling

8. Functional Requirements
ID	Requirement	Priority
FR-01	Accept text-based meeting transcripts	P0
FR-02	Generate structured meeting summaries	P0
FR-03	Extract key decisions and conditions	P0
FR-04	Extract action items, owners and deadlines	P0
FR-05	Validate LLM output using Pydantic	P0
FR-06	Store and retrieve meeting information	P0
FR-07	Answer historical meeting questions	P0
FR-08	Generate follow-up email drafts	P0
FR-09	Support document uploads	P1
FR-10	Implement hybrid retrieval	P1
FR-11	Rerank retrieved chunks	P1
FR-12	Display supporting transcript evidence	P1
FR-13	Implement authentication and access control	P1
FR-14	Provide execution traces and audit logs	P1
FR-15	Track action item status	P1
FR-16	Integrate external productivity tools	P2
FR-17	Support human approval before external actions	P2
FR-18	Process audio recordings	P2
FR-19	Support real-time meeting transcription	P3
FR-20	Generate organization-level analytics	P3

P0: Essential · P1: Production readiness · P2: Advanced · P3: Future expansion

9. AI System Architecture

### Implemented workflows

Meeting analysis validates the submitted text and account quota, optionally calls the configured LLM, validates the report with Pydantic, chunks the transcript, and stores the report and chunks in SQLite. Without an LLM key, deterministic extraction is used.

Historical Q&A filters chunks by the authenticated account's organization, combines sparse word-count cosine similarity with keyword overlap, returns citations, abstains when no evidence is found, and stores a trace. Dense query embeddings, reranking, and a vector database are not implemented.

The shared workflow services power both Streamlit and the optional FastAPI adapter. Streamlit signup, login, and logout use the existing SQLite account service; the bearer token is held in server-side Streamlit session state.

### Planned semantic RAG workflow

Meeting Processing Pipeline

1. Receive transcript or uploaded document.
2. Validate and preprocess input.
3. Extract structured meeting information using an LLM.
4. Validate output against the MeetingReport schema.
5. Retry recoverable validation failures within configured limits.
6. Chunk original transcript.
7. Generate semantic embeddings. (Planned; current implementation uses sparse token counts.)
8. Store transcript chunks, metadata and meeting reports.
9. Display structured results.

RAG Question-Answering Pipeline

1. Receive user question.
2. Authenticate user and determine authorized meetings.
3. Classify query intent.
4. Generate query embeddings. (Planned.)
5. Perform semantic and keyword retrieval. (Current retrieval is lexical hybrid only.)
6. Apply metadata filters.
7. Rerank candidate chunks. (Planned.)
8. Assess evidence sufficiency.
9. Construct grounded LLM prompt.
10. Generate answer with citations, or use the deterministic fallback when no LLM key is configured.
11. Record retrieval metrics and execution traces.

When sufficient evidence is unavailable, the system must explicitly communicate that the answer could not be found.

Agentic Execution Pipeline

1. Interpret user intent.
2. Select an appropriate workflow.
3. Identify required tools.
4. Retrieve supporting meeting information.
5. Prepare proposed external action.
6. Request human approval when required.
7. Execute authorized tool.
8. Validate execution result.
9. Record audit information.
10. Return final status.

10. Proposed Agent Architecture (not implemented)
Agent	Responsibility
Supervisor Agent	Intent classification and workflow routing
Meeting Analysis Agent	Extract structured meeting information
Retrieval Agent	Search historical meeting knowledge
Verification Agent	Validate answers against evidence
Task Management Agent	Create and track action items
Communication Agent	Prepare follow-up communications
Scheduling Agent	Propose and schedule follow-up meetings

Agents should be implemented only where dynamic decision-making provides measurable value. Deterministic operations should remain ordinary workflow nodes to reduce latency, complexity and cost.

11. Technology Stack
Layer	Current implementation	Planned / optional
Programming language	Python 3.11	Python
MVP frontend	Streamlit	React / Next.js landing page remains separate
API interface	Optional FastAPI adapter	Independent deployment if required
Workflow orchestration	Direct Python service functions	LangGraph if justified by future workflows
LLM integration	Groq / OpenAI-compatible API; deterministic fallback	Additional providers
Schema validation	Pydantic	Pydantic
Meeting persistence	SQLite (ephemeral on Community Cloud)	Managed PostgreSQL for durability
Retrieval	Sparse token-count vectors plus keyword overlap	Dense embeddings, pgvector/other vector store, reranking
Caching	Streamlit resource cache for reusable service objects	Model caching only if a model is introduced
Authentication	Existing password/account service and server-side Streamlit sessions	Production identity provider / OAuth
Evaluation	Custom evaluation dataset and tests	Expanded retrieval/generation evaluation
Deployment	Streamlit Community Cloud target (free tier; no durability guarantee)	Other infrastructure only by approval
CI/CD	GitHub Actions	Additional deployment automation

LangGraph, `all-MiniLM-L6-v2`, ChromaDB, PostgreSQL, Redis, MCP, Langfuse, AWS, and Docker are not current dependencies or deployed components. Future selections remain provisional and require validation.

12. Data Requirements

Meeting

- Meeting ID
- Organization ID
- Meeting title
- Meeting date
- Participants
- Original transcript
- Generated summary
- Creation timestamp

Action Item

- Action item ID
- Meeting ID
- Task description
- Assigned owner
- Deadline
- Status
- Dependencies
- Supporting evidence

Decision

- Decision ID
- Meeting ID
- Decision description
- Conditions
- Supporting evidence
- Decision timestamp

Transcript Chunk

- Chunk ID
- Meeting ID
- Organization ID
- Chunk text
- Sparse token-count vector (current); dense embedding (planned)
- Speaker information, when available
- Source offsets
- Timestamp, when available

Audit Log

- Execution ID
- User ID
- Workflow name
- Selected tool
- Approval status
- Execution status
- Latency
- Token consumption
- Estimated cost

13. API Requirements
Method	Endpoint	Purpose
POST	/api/v1/meetings	Submit a meeting
GET	/api/v1/meetings	List authorized meetings
GET	/api/v1/meetings/{id}	Retrieve meeting details
DELETE	/api/v1/meetings/{id}	Delete meeting
POST	/api/v1/query	Ask historical questions
GET	/api/v1/action-items	Retrieve assigned tasks
PATCH	/api/v1/action-items/{id}	Update task status
POST	/api/v1/follow-ups	Generate follow-up draft
POST	/api/v1/workflows/{id}/approve	Approve external action
GET	/api/v1/workflows/{id}/trace	Retrieve execution trace
GET	/health	Service health check

14. Non-Functional Requirements
Metric	Proposed target
API availability	99.9% monthly
Historical Q&A latency	p95 under 5 seconds
Meeting processing latency	p95 under 30 seconds for transcripts up to 5,000 words
Structured output validity	At least 99% after bounded retries
Retrieval Recall@5	At least 90%
Answer faithfulness	At least 95%
Action item extraction F1	At least 90%
Cross-tenant data leakage	Zero tolerated
External action approval	100% where required

These are proposed engineering targets, not measured production results.
Streamlit Community Cloud's free tier does not provide the availability or durable-storage guarantees in this table.

15. AI Evaluation Strategy

Retrieval Evaluation

- Recall@K
- Precision@K
- Mean Reciprocal Rank
- NDCG
- Retrieval latency

Generation Evaluation

- Faithfulness
- Answer relevance
- Citation correctness
- Hallucination rate
- Structured output validity

Information Extraction Evaluation

- Action item precision and recall
- Owner identification accuracy
- Deadline extraction accuracy
- Decision extraction F1 score
- Preservation of conditional statements

Agent Evaluation

- Tool selection accuracy
- Task completion rate
- Workflow failure rate
- Unauthorized action attempts
- Cost per successful execution

Create a manually annotated evaluation dataset containing representative meeting transcripts, expected outputs, historical questions and unanswerable questions.

16. Security and Privacy

The following are security requirements and roadmap goals; they are not all provided by the current ephemeral SQLite deployment.

- Encrypt data in transit and at rest.
- Implement role-based access control.
- Enforce tenant isolation during retrieval.
- Protect confidential meeting transcripts.
- Prevent prompt injection from uploaded documents.
- Store API credentials securely.
- Implement configurable data retention.
- Support permanent deletion of meeting data.
- Require approval before sending emails or creating external tasks.
- Maintain auditable records of external actions.
- Obtain appropriate consent before recording meetings.

17. Failure Handling
Failure scenario	Mitigation
Invalid LLM output	Schema validation and bounded retries
LLM API unavailable	Retry with backoff and optional fallback
Missing meeting evidence	Abstain from answering
Poor retrieval quality	Hybrid search and reranking
Duplicate transcript	Content hashing and idempotency
Vector database unavailable	Retry and report degraded service
External tool failure	Report status and retry safely
Excessive token consumption	Token budgets and context limits
Prompt injection	Treat transcript content as untrusted data
Unauthorized action	Reject execution and record audit event

18. Observability and Explainability

The platform should expose:

- Workflow execution status
- Selected agent and tool
- Routing decisions and concise decision explanations
- Retrieved transcript chunks
- Semantic similarity scores
- Reranking scores
- Source citations
- LLM latency
- Token consumption
- Estimated execution cost
- Error and retry history
- Human approval status

The system should provide observable execution evidence rather than exposing private model chain-of-thought.

19. Business Success Metrics

- Reduction in meeting documentation time
- Percentage of correctly captured action items
- Reduction in time spent searching historical decisions
- Weekly active users
- Meetings processed per organization
- Action item completion rate
- User satisfaction score
- Cost per processed meeting
- Cost per answered question

Illustrative ROI

For an organization conducting 100 meetings per month:

- Manual documentation: 20 minutes per meeting
- AI-assisted review: 3 minutes per meeting
- Estimated time saved: 28.3 hours per month
- Assumed employee cost: ₹1,000 per hour
- Estimated gross productivity benefit: ₹28,333 per month

Net benefit must account for infrastructure, LLM usage, integration and maintenance costs.

20. Acceptance Criteria

The current Streamlit MVP acceptance checks are:

- Users can submit and retrieve meeting transcripts.
- Structured reports pass schema validation.
- Missing owners and deadlines are not invented.
- Conditional decisions are preserved accurately.
- Historical questions return source-grounded answers.
- Unanswerable questions receive appropriate abstentions.
- Retrieval and generation quality are measured.
- Users cannot access unauthorized meetings.
- Workflow failures are handled gracefully.
- Streamlit starts with `streamlit run streamlit_app.py` without a separate API service.
- Account and demo workspaces are isolated, and configured daily limits are enforced.
- Local secrets, private data, virtual environments, and generated caches are excluded from Git.
- External actions, when enabled, require appropriate authorization and approval.

Production durability, semantic embeddings, advanced evaluation, and enterprise security remain planned work; the current SQLite deployment is not suitable for durable confidential data.

21. Development Roadmap
Sprint	Deliverables
Week 1	Refactor MVP, Git repository, modular architecture
Week 2	FastAPI, PostgreSQL, document ingestion
Week 3	Advanced chunking, hybrid search, reranking
Week 4	Evaluation framework, citations, observability
Week 5	LangGraph agentic workflows and MCP tools
Week 6	Authentication, security, human-in-the-loop
Week 7	Streamlit Community Cloud readiness and CI/CD; no public deployment without approval
Week 8	Persistence evaluation, load testing, optimization, documentation and demo

22. Out of Scope for Initial Production Release

- Training a proprietary foundation model
- Building a video conferencing platform
- Fully autonomous external actions without approval
- Employee performance scoring
- Real-time transcription at enterprise scale
- Unrestricted access to organizational meeting data

23. Final Product Positioning

MeetBrain AI's vision is an enterprise meeting intelligence and organizational knowledge platform. The current MVP provides structured extraction, account-scoped SQLite workspaces, lexical hybrid RAG, and optional follow-up drafts; advanced semantic RAG, agent orchestration, durable managed storage, and productivity integrations remain planned.