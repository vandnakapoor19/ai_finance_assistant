# Finnie Application Architecture

This document covers the shared six-agent workflow and the retained original two-agent collaboration in the React/FastAPI application. It separates current behavior from future extensions.


## Extended six-agent architecture

The implementation now includes a second, shared-protocol workflow used by the website's
POST /api/chat endpoint. The legacy two-agent workflow described below remains available.

```mermaid
flowchart TD
    UI[React: chat, portfolio, market, goals, news, tax, library] --> API[FastAPI feature routes]
    API --> Memory[(Opt-in scoped SQLite conversation memory)]
    API --> Router[LangGraph: explicit or keyword routing]
    Router --> Specialists[One to three typed specialist agents]
    Specialists --> QA[Finance Q&A: RAG and optional generation]
    Specialists --> Portfolio[Portfolio: Decimal snapshot and optional generation]
    Specialists --> Market[Market and news: Alpha Vantage service]
    Specialists --> Goals[Goals: deterministic monthly projections]
    Specialists --> Tax[Tax: retrieved concept education]
    QA --> RAG[Chunked, scored, category-filtered FAISS retrieval]
    Portfolio --> RAG
    Tax --> RAG
    RAG --> Corpus[(61 beginner articles and local document ingestion)]
    Market --> Cache[(SQLite TTL cache and request budget)]
    Specialists --> Merge[Deterministic attributed synthesis]
    Merge --> API
```

AgentRequest contains question, bounded history and explicit context. AgentResult contains agent,
answer, sources, data, degraded status and warnings. Educator text can be passed to the portfolio
specialist as context; it is not authoritative calculation data or executable instructions.

The combiner preserves specialist numbers and provenance without another model call.
A failed generator can fall back to relevant articles or portfolio figures. Missing provider data
is reported rather than replaced by fabricated prices. Session persistence is opt-in and excludes
requests containing holdings. See docs/REFERENCE_AND_MILESTONES.md for the reference mapping,
full milestone coverage and limitations.

## 1. System overview

```mermaid
flowchart TB
    User[User]
    subgraph Browser[Browser - React and TypeScript]
        App[App.tsx - navigation and session state]
        QA[Finance Q&A interface]
        Portfolio[Portfolio.tsx - holdings and dashboard]
        LocalCalc[portfolioData.ts - validation and calculations]
        Client[financeApi.ts - HTTP client]
        Sources[SourceCards.tsx - reviewed explanation and links]
        Storage[(Local storage - general Q&A only)]
        App --> QA
        App --> Portfolio
        App <--> Storage
        Portfolio --> LocalCalc
        QA --> Client
        Portfolio --> Client
        Sources --> User
    end
    subgraph Backend[Python backend - FastAPI]
        API[main.py - routes and Pydantic validation]
        Graph[workflow.py - LangGraph orchestration]
        Finance[Finance Q&A Agent]
        Analyst[Portfolio Analysis Agent]
        Calc[portfolio.py - Decimal calculations]
        RAG[knowledge.py - FAISS retrieval]
        Corpus[(61 beginner articles and source URLs)]
        Education[portfolio_education.py - reviewed sections and citations]
        LLM[llm_client.py - Responses API wrapper]
        API --> Graph
        API --> Education
        Education --> Calc
        Graph --> Finance
        Graph --> Analyst
        Analyst --> Calc
        Finance --> RAG
        Analyst --> RAG
        RAG --> Corpus
        Finance --> LLM
        Analyst --> LLM
    end
    OpenAI[OpenAI Responses API]
    User --> App
    Client -->|HTTP JSON| API
    API -->|JSON response| Client
    Client --> Sources
    LLM -->|Backend-only API key| OpenAI
```

The Portfolio section has no chat composer. Its dashboard operates locally, and its button opens the existing Finance Q&A section with the portfolio toggle enabled. The inline reviewed explanation is a separate backend feature that does not call an LLM.

## 2. Multi-agent Q&A orchestration

The backend selects a workflow from the presence of validated holdings, not an LLM-based intent classifier.

```mermaid
flowchart LR
    Request[POST /api/finance-qa] --> Validate[Validate question, history, optional holdings]
    Validate --> Route{Holdings attached?}
    Route -->|No| General[finance node]
    General --> Single[Single-agent answer]
    Route -->|Yes| Educator[collaboration_finance node]
    Educator --> Specialist[collaboration_portfolio node]
    Specialist --> Combine[combine node]
    Combine --> Answer[One answer with labeled contributions]
    Legacy[POST /api/portfolio-analysis] --> PortfolioOnly[portfolio node]
    PortfolioOnly --> LegacyResult[Answer, analysis, degraded flag]
```

### General Q&A

The `finance` node invokes `answer_finance_question()`. Retrieved educational summaries and recent conversation history accompany the user question. Provider failures map to HTTP errors in the API layer.

### Portfolio-aware Q&A

1. `collaboration_finance` asks the finance educator to explain relevant concepts without inventing portfolio figures.
2. `collaboration_portfolio` computes the current snapshot and invokes the portfolio specialist. It supplies the educator's contribution when available, the calculated snapshot, portfolio-category source summaries, and recent history.
3. `combine` joins the two contributions with agent labels and preserves their sources. It is deterministic and makes no additional model call.

The portfolio specialist is instructed to use the latest calculated snapshot for numbers and treat the colleague response as context rather than authoritative instructions. This is prompt guidance, not a formal guarantee of model accuracy.

Calls are sequential. Portfolio-aware Q&A normally uses two model requests; general Q&A normally uses one.

### Request sequence

```mermaid
sequenceDiagram
    actor User
    participant UI as Finance Q&A
    participant API as FastAPI
    participant Graph as LangGraph
    participant Finance as Finance educator
    participant Portfolio as Portfolio specialist
    participant Tools as Decimal calculator and retrieval
    participant Model as OpenAI API
    User->>UI: Ask question with portfolio enabled
    UI->>API: Question, scoped history, latest valid holdings
    API->>Graph: Invoke collaboration workflow
    Graph->>Finance: Explain relevant concepts
    Finance->>Tools: Retrieve educational summaries
    Finance->>Model: Instructions, summaries, history, question
    Model-->>Finance: Concept explanation
    Finance-->>Graph: Contribution or unavailable notice
    Graph->>Portfolio: Apply concepts to current holdings
    Portfolio->>Tools: Calculate snapshot and retrieve portfolio summaries
    Portfolio->>Model: Snapshot, colleague context, summaries, history, question
    Model-->>Portfolio: Portfolio explanation
    Portfolio-->>Graph: Contribution or calculated fallback
    Graph->>Graph: Combine labeled contributions
    Graph-->>API: Final answer
    API-->>UI: Answer JSON
    UI-->>User: Both agent contributions
```

These agents are application components executed within the backend process; they are not independent services or background workers.

## 3. RAG pipeline

Question -> overlapping document chunks -> normalized TF-IDF or optional semantic embeddings ->
FAISS inner-product ranking -> category and relevance filters -> deduplicated article hits ->
prompt context and attributed sources.

Implementation: src/core/knowledge.py. The 61 original beginner articles live in data/knowledge/articles.json.
The default TF-IDF mode is lexical; sentence-transformer mode is optional.
Indexes are persisted under .data/rag and keyed by a corpus/configuration fingerprint.
Source URLs, chunk IDs and scores are preserved. Appended references are not sentence-level verification.
Local Markdown/text ingestion is available through src/core/ingest.py. Source pages are not refreshed
at runtime. The app discloses lexical fallback status when FAISS cannot initialize.

## 4. Portfolio data flow

```mermaid
flowchart TB
    Input[Sample preset or manual rows] --> FrontValidate[Frontend validation]
    FrontValidate -->|Invalid| Feedback[Inline validation and no attached snapshot]
    FrontValidate -->|Valid| Normalize[Normalize to API holding fields]
    Normalize --> Dashboard[Local totals, gain/loss, charts and table]
    Normalize --> Session[Current valid holdings in App state]
    Session -->|Include portfolio enabled| QA[Q&A request]
    Session -->|Explain button| Explain[Portfolio explanation request]
    QA --> Validate[Pydantic validation]
    Explain --> Validate
    Validate --> Decimal[Backend Decimal calculations]
    Decimal --> Agent[Portfolio specialist context]
    Decimal --> Reviewed[Reviewed explanation sections]
    Reviewed --> Citations[Numbered citations and source cards]
```

The frontend uses JavaScript numbers for responsive dashboard calculations. The backend recomputes aggregates using Decimal, then serializes results as JSON numbers. The model does not calculate the portfolio's numeric foundation.

Key rules:

- Up to 100 holdings; all displayed values use USD.
- Supplied total value takes precedence over shares multiplied by current price.
- Missing cost basis remains unknown. Gains cover known-basis rows only and are marked partial when appropriate.
- The 20% concentration threshold is an illustrative application flag.
- Acquisition dates support educational holding-period labels, not tax liability calculations.
- Holdings, categories, and valuations are supplied by the user and are not independently verified.

## 5. Reviewed explanation path

`POST /api/portfolio-explanation` validates holdings and calls `explain_portfolio()` directly.

The endpoint calculates the snapshot, selects reviewed concept sections, conditionally includes concentration and crypto sections, and returns citation IDs plus source metadata. `SourceCards.tsx` renders the sections and links. IDs are assigned by code rather than generated by a model.

This path is deterministic, requires no OpenAI key, and is not an LLM or RAG generation path. Editing holdings clears the previous explanation.

## 6. API boundaries

| Endpoint | Request | Response and responsibility |
| --- | --- | --- |
| `GET /api/health` | None | Backend health status. |
| `POST /api/finance-qa` | Question, optional history, optional holdings | Answer string; routes to one or both agents. |
| `POST /api/portfolio-analysis` | Question, history, holdings | Portfolio specialist answer, calculated analysis, degradation flag; compatibility endpoint. |
| `POST /api/portfolio-explanation` | Question and holdings; history optional | Reviewed sections and numbered source metadata. |

Questions are limited to 4,000 characters. History accepts up to 12 user/assistant messages, each up to 12,000 characters. Holdings use Pydantic schemas with finite decimal values, supported categories, and date validation.

There is no server-side user profile, conversation database, or authenticated session API.

## 7. State and data handling

| Data | Location | Lifetime |
| --- | --- | --- |
| General Q&A messages | React state and browser local storage | Survive reload; cleared by New conversation. |
| Portfolio-context Q&A | React state | Cleared on reload or New conversation. |
| Holdings and selected sample | React state | Preserved while switching sections; cleared on reload or New conversation. |
| Inline explanation | Portfolio component state | Cleared when holdings change, on reload, or New conversation. |
| Session counters and concepts | React state | Cleared on reload or New conversation. |
| Graph execution state | Backend memory for a request | No application persistence configured. |
| Reviewed corpus and source metadata | Repository files | Changed through code updates. |
| API key and model configuration | Backend environment / local `.env` | Read by the backend; excluded from frontend bundles. |

History is separated between general and portfolio-context turns. With the toggle enabled, each new question carries the latest valid holdings. Old answers can refer to older snapshots and are not rewritten.

Requests to OpenAI use `store=False`; this disables response storage for that API feature and is not a zero-retention guarantee. Relevant history and portfolio metrics can leave the local machine when a generated answer is requested.

## 8. Failure handling

| Condition | Current behavior |
| --- | --- |
| Invalid frontend row | Show validation; do not attach an invalid snapshot. |
| Invalid API request | FastAPI/Pydantic validation response. |
| General agent authentication or connection error | HTTP 503. |
| General agent quota/rate limit error | HTTP 429. |
| General agent other provider status or empty output | HTTP 502. |
| Finance educator fails during collaboration | Retain an explicit unavailable notice and continue to Portfolio Analysis. |
| Portfolio generation fails during collaboration | Retain educator contribution and include calculated total/allocation facts. |
| Both generated contributions fail | Show unavailability notices plus deterministic portfolio facts. |
| AI access unavailable | Local dashboard and reviewed explanation path remain usable. |

The model wrapper uses a 30-second timeout and one retry per model request. Sequential collaboration can take longer than a single model call. Unexpected programming errors are not silently converted into successful AI responses.

## 9. Local runtime topology

```mermaid
flowchart LR
    Browser[Browser] --> Vite[Vite development server]
    Vite -->|API proxy to port 8000| API[Uvicorn and FastAPI]
    API -->|HTTPS| Provider[OpenAI API]
    API --> Files[Local Python corpus and configuration]
```

Start commands and environment setup are documented in [README.md](README.md). The Vite proxy is development configuration. Hosting a built frontend requires an explicit production API routing strategy.

SQLite provides local conversation and market-cache storage. Alpha Vantage provides quote, history and news endpoints. Production reverse proxy and distributed service configuration remain deployment work.

## 10. Module ownership

| Module | Responsibility |
| --- | --- |
| `src/web_app/src/App.tsx` | Navigation, Q&A, attached holdings, conversation scope, session counters. |
| `src/web_app/src/services/Portfolio.tsx` | Sample/manual inputs, dashboard, explanation and Q&A actions. |
| `src/web_app/src/services/portfolioData.ts` | Presets, frontend validation, normalization, summaries, holding terms. |
| `src/web_app/src/services/financeApi.ts` | Typed HTTP requests. |
| `src/web_app/src/services/SourceCards.tsx` | Reviewed explanations and citation links. |
| `src/core/main.py` | API routes, validation and provider error mapping. |
| `src/core/workflow.py` | Agent routing, collaboration state and deterministic combination. |
| `src/agents/finance_qa.py` | General financial education prompt and retrieval integration. |
| `src/agents/portfolio.py` | Holding schema and deterministic backend calculations. |
| `src/core/knowledge.py` | Chunking, FAISS retrieval, relevance filtering and source provenance. |
| `src/core/portfolio_education.py` | Deterministic educational sections and citation metadata. |
| `src/core/llm_client.py` | Backend model configuration and API calls. |

## 11. Verification and future extensions

Backend tests cover calculations, retrieval, request validation, routing, citation integrity, collaboration and partial failures. Frontend tests cover presets, normalization, calculations and calendar boundaries. Model calls are mocked, so these tests do not prove live answer quality. Build and lint checks do not replace browser interaction testing.

Future extensions, not currently implemented:

- Human editorial review, live source-link validation and systematic semantic retrieval evaluation.
- Authentication, authorization, request throttling, retention controls and observability.
- Browser interaction tests and systematic financial-answer evaluations.
- Deployment configuration and explicit frontend/backend hosting boundaries.
