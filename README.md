# Finnie - AI Finance Assistant

A conversational financial education app with six specialized agents, a portfolio dashboard, and a lightweight retrieval-augmented generation (RAG) knowledge base.

Built with React, TypeScript, FastAPI, LangGraph, and the OpenAI Responses API. This repository implements a local six-agent educational application. It provides education rather than personalized investment or tax advice.


## Extended milestones and reference app

The six-agent implementation is documented in
[Reference mapping and milestone coverage](docs/REFERENCE_AND_MILESTONES.md).
The website now includes Market Analysis, Goal Planning, News Synthesizer, Tax Education and a
Learning Library alongside the existing Finance Q&A and portfolio dashboard.

### Configure the new features

Keep existing values in your private .env. Add ALPHA_VANTAGE_API_KEY to enable market and news
requests; never put it in frontend code. ALPHA_VANTAGE_DAILY_BUDGET defaults to 25 requests
per rolling 24 hours, with an additional five-request rolling-minute budget.

Install updated dependencies and build the FAISS index:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe -m src.core.knowledge --build
```

The default RAG_EMBEDDING_BACKEND=tfidf runs offline and uses lexical TF-IDF embeddings with FAISS.
For optional semantic retrieval:

```powershell
.venv\Scripts\python.exe -m pip install -r requirements-semantic.txt
```

Set RAG_EMBEDDING_BACKEND=semantic in .env, rebuild the index, and restart the backend.
The first semantic build downloads the configured sentence-transformer model.
Semantic inference has not been validated by the default offline checks.

### Add educational documents

The corpus has 61 original beginner articles across 11 categories, a linked 61-term glossary,
42 reference records, and seven synthetic portfolio test fixtures with expected results.
Articles include explanations, illustrative examples, and knowledge checks. An AI editorial
pass and dated source checks are recorded; no human or publisher approval is claimed.
See [knowledge acceptance](docs/KNOWLEDGE_BASE_ACCEPTANCE.md) for evidence and review scope.
To import local documents, create Markdown or text files with this structure:

```text
# Document title
Source: https://example.org/original-resource
Category: bonds

Your educational content here, at least thirty words. Use material you have permission to include,
preserve the source reference, and check the explanation for accuracy before publishing it.
```

```powershell
.venv\Scripts\python.exe -m src.core.ingest --directory path/to/articles
.venv\Scripts\python.exe -m src.core.knowledge --build
```

Restart the backend after ingestion. The glossary is maintained separately in data/knowledge/glossary.json.

### Use the website

- Enable **Let Finnie choose specialists** in Finance Q&A for bounded multi-intent routing.
  A question such as "Explain capital gains tax and the current price of AAPL" can use both tax and market agents.
- Open **Market Analysis** and explicitly load ETF proxy quotes or daily history.
  SPY, QQQ and DIA represent ETFs, not index levels. Provider timestamps and stale status are visible.
- Open **Goal Planning** and enter a target and assumptions. The chart is an illustrative projection,
  with contributions at month end; it is not an investment forecast.
- Open **News Synthesizer** for attributed publisher summaries. Access depends on the Alpha Vantage plan.
- Use **Tax Education** for general concepts and **Learning Library** to search articles and browse the glossary.

Optional local memory is off by default. When enabled, it stores up to 60 turns per API session
in .data/sessions.sqlite3 and supplies six recent turns as context. Expired rows are purged on
store access after seven days. Requests containing holdings do not use persistent API memory.
New conversation clears the previous API session. Existing browser-local general chat storage remains.
The .data directory also holds the FAISS index and market cache and is excluded from Git.

### Additional API endpoints

| Endpoint | Purpose |
| --- | --- |
| POST /api/chat | Typed agent requests, optional auto routing and session memory |
| POST /api/goals/project | Deterministic projection without a model call |
| GET /api/market/overview | Quotes and per-symbol failures |
| GET /api/market/{symbol}/history | Daily closes |
| GET /api/knowledge | Category/text-filtered articles and active retrieval backend |
| GET /api/glossary | Search financial definitions |
| DELETE /api/sessions/{session_id} | Clear saved local conversation memory |

The legacy endpoints below remain available. The website now uses /api/chat for Q&A.
The app remains a local single-user development application; session IDs do not authenticate users.
Live provider calls, optional semantic inference and interactive browser behavior require separate verification.

## Architecture documentation

See [Application Architecture](ARCHITECTURE.md) for component diagrams, multi-agent and RAG flows, API boundaries, state handling, and failure behavior. Mermaid diagrams render in compatible Markdown viewers.

## Features

### Finance Q&A

- Beginner-friendly explanations with recent conversation history and educational source links.
- General questions use the Finance Q&A Agent.
- With **Include my current portfolio** enabled, both agents contribute to one answer: the finance educator explains concepts, then the portfolio specialist applies them to your holdings.
- Responses identify each agent's contribution. One contribution remains available if the other fails.
- Questions without portfolio context retain their general Q&A history separately from portfolio-context turns.

Example question:

> Explain diversification in simple terms, then use my portfolio to identify concentrations.

### Portfolio dashboard

- **Use a sample** or **Type it in**, with up to 100 editable holdings. CSV upload is currently removed from the UI.
- Five sample presets: Balanced, Concentrated, Whole-life mix, Cautious saver, and Crypto enthusiast.
- Total value, holding/lot count, and unrealized gain/loss for rows with known cost basis.
- Asset allocation donut chart, account-purpose bars, and detailed holdings table.
- Illustrative concentration flags above 20%, crypto exposure observations, and fund-overlap limitations.
- Educational holding-period labels and acquisition dates.
- **Explain these in plain language** provides reviewed explanations with numbered citations and clickable source cards, without needing an API key.
- **Ask about this portfolio in Finance Q&A** opens the shared Q&A section. There is no separate portfolio chat input.

All sample values and prices are illustrative. The portfolio dashboard uses supplied values; separate market panels can fetch provider data.

### Session learning

- Question count, distinct source URLs opened, and explored concepts.
- Concept buttons for Accounts, Savings, CD, Money market, and Compound interest.
- Sources opened measures link clicks, not whether a source was actually read.

## Architecture

```text
React UI
  |
  +-- Portfolio inputs -> local validation and dashboard calculations
  |     +-- Explanation button -> FastAPI -> reviewed sections and source cards
  |
  +-- Finance Q&A -> FastAPI -> LangGraph
        |
        +-- Without holdings -> Finance Q&A Agent -> response
        |
        +-- With holdings -> Finance Q&A Agent
                             -> Portfolio Analysis Agent + calculated snapshot
                             -> attributed combined response
```

The collaboration is sequential: the portfolio specialist receives the educator's contribution alongside the latest calculated snapshot. A deterministic combiner preserves both contributions and their sources without a third model call. Portfolio-aware Q&A normally makes two model calls, which can increase latency and API usage.

Portfolio calculations remain available when AI generation fails. If portfolio generation fails during collaboration, the combined response includes calculated total value and allocations. General Q&A returns HTTP errors for provider failures.

Market Analysis, Goal Planning, News Synthesizer, and Tax Education are enabled through the shared-protocol workflow described above.

## RAG implementation

The checked-in corpus contains 61 categorized original educational articles, with a separate glossary.
Documents are chunked with overlap and embedded into a fingerprinted FAISS index.
Default TF-IDF embeddings run offline; optional sentence-transformer embeddings provide semantic retrieval.
Retrieval applies category and relevance filters and preserves source URLs and chunk IDs.
If FAISS is unavailable, the app reports lexical fallback status. The strict index CLI fails on errors.
The portfolio inline explanation button retains its separate reviewed deterministic text.

## Requirements

- Python 3.11 or newer; development checks have run with Python 3.13.
- Node.js 24 LTS and npm; the frontend tests execute TypeScript using Node's built-in support.
- An OpenAI API key with access to the configured model for generated Q&A.

The portfolio dashboard and reviewed explanations work without an API key. The backend can start without one.

## Local setup

For containers and an existing AWS EC2 host, see [Docker and AWS deployment](docs/DOCKER_AWS.md).
Run `docker compose up -d --build` with Docker running, then open http://localhost:8080.

Run these commands from the repository root in PowerShell.

### 1. Install backend dependencies

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

If `.venv` already exists, reuse it instead of creating it again.

### 2. Configure the environment

Copy `.env.example` to `.env` if you do not already have a local `.env` file. Set:

```dotenv
OPENAI_API_KEY=your_api_key_here
OPENAI_MODEL=gpt-4.1-mini
```

Keep `.env` private. It is excluded from Git. `OPENAI_MODEL` is optional and defaults to `gpt-4.1-mini`.

### 3. Start both servers

Install frontend dependencies once, then start the full app from the repository root:

```powershell
npm --prefix src/web_app ci
npm run dev
```

The same npm run dev command also works inside src/web_app. It starts FastAPI, waits for its
health check, then starts Vite. Keep the terminal open. Ctrl+C stops servers launched by this command;
an existing healthy backend is reused and left running. Restart the command after changing Python
files; frontend edits reload automatically.

- Open the local URL printed by Vite.
- Backend health: http://127.0.0.1:8000/api/health
- API documentation: http://127.0.0.1:8000/docs

To manage servers separately, run the following in two terminals:

```powershell
.venv\Scripts\python.exe -m uvicorn src.core.main:app --reload
npm --prefix src/web_app run dev:frontend
```

## Using your portfolio in Q&A

1. Open Portfolio Analysis.
2. Select a sample or enter valid holdings.
3. Review the charts and optional plain-language explanation.
4. Choose **Ask about this portfolio in Finance Q&A**.
5. Keep **Include my current portfolio** enabled and ask your question.

Each portfolio-aware question sends the latest valid snapshot. Uncheck the toggle to ask without attaching holdings. Incomplete or invalid rows are not attached. Previous answers describe the snapshot available when they were generated.

## Holding fields and calculations

| Field | Purpose |
| --- | --- |
| `name` | Required display name; a ticker is not required for savings, property, or gold. |
| `ticker` | Optional security or crypto symbol. |
| `asset_class` | `us_equity`, `intl_equity`, `bond`, `cash`, `real_estate`, `precious_metals`, `crypto`, or `other`. |
| `vehicle` | `stock`, `etf`, `mutual_fund`, `bond`, `cash`, `property`, `metal`, `crypto`, or `other`. |
| `account_type` | `brokerage`, `401k`, `403b`, `ira`, `roth_ira`, `529`, `hsa`, `savings`, or `other`. |
| `shares` | Quantity; defaults to 1. |
| `current_value` | Total current value. Takes precedence over price if both are supplied. |
| `current_price` | Per-unit price, multiplied by shares when total value is absent. |
| `cost_basis_per_share` | Optional original cost per unit. |
| `acquisition_date` | Optional date in `YYYY-MM-DD` format; cannot be in the future. |

Use USD throughout. Numeric inputs accept up to four decimal places; each holding's current total value must be positive and no greater than 1 trillion.

```text
Current value = supplied total value OR shares * supplied current price
Unrealized gain/loss = current value - shares * cost basis per share
Allocation percentage = holding value / portfolio total * 100
```

Missing basis remains unknown rather than becoming zero. The gain/loss total is unavailable when no basis is known and is marked partial when only some rows have basis. The local dashboard uses JavaScript numbers; backend financial calculations use Decimal before converting results to JSON numbers.

The Term column identifies retirement account types separately. For non-cash brokerage holdings with acquisition dates, it shows an educational U.S. short/long-term label as of today: exactly one year is short-term, more than one year is long-term. Special acquisition rules, sale dates, withdrawal taxes, and tax liability are not calculated. Other account types are not classified.

## API

| Method | Endpoint | Behavior |
| --- | --- | --- |
| GET | `/api/health` | Backend status. |
| POST | `/api/finance-qa` | General Q&A, or both-agent collaboration when holdings are supplied. |
| POST | `/api/portfolio-analysis` | Portfolio specialist and calculated analysis; retained for compatibility. |
| POST | `/api/portfolio-explanation` | Reviewed educational sections and numbered sources. |

Example collaborative Q&A request:

```json
{
  "question": "Explain diversification using my portfolio",
  "history": [],
  "holdings": [
    {"symbol": "Equity fund", "value": 6000, "asset_class": "Stocks"},
    {"symbol": "Bond fund", "value": 4000, "asset_class": "Bonds"}
  ]
}
```

The UI converts its asset-class codes into API labels: Stocks, International stocks, Bonds, Cash, Real estate, Precious metals, Crypto, and Other. API holdings accept optional name, account type, shares, basis, and acquisition date metadata.

Q&A returns an `answer` string. Questions accept up to 4,000 characters, with up to 12 user/assistant history messages. The backend does not maintain server-side conversation sessions.

## Project structure

```text
src/
  agents/
    finance_qa.py              General educational agent and retrieval integration
    portfolio.py               Holding validation and portfolio calculations
  core/
    main.py                    FastAPI endpoints and request schemas
    workflow.py                LangGraph routing, collaboration, and combination
    knowledge.py               Chunking, FAISS retrieval and provenance
    llm_client.py              Model configuration and Responses API wrapper
    portfolio_education.py     Reviewed inline explanations and source metadata
  web_app/
    src/
      App.tsx                  Navigation, shared Q&A, session state
      App.css                  Application and portfolio styling
      services/
        Portfolio.tsx          Portfolio inputs, presets, and dashboard
        portfolioData.ts       Frontend validation, calculations, and presets
        financeApi.ts          Backend requests and shared types
        SourceCards.tsx        Inline explanations and citation cards
        SidebarIcon.tsx        Outline navigation icons
        MessageText.tsx        Chat text and clickable source URLs
        concepts.ts            Reviewed concept definitions
    tests/
      portfolio.test.mjs       Frontend data and calculation tests
 tests/
  test_agents.py               Backend, routing, collaboration, and API tests
```

## Tests and checks

From the repository root:

```powershell
.venv\Scripts\python.exe -m pytest --cov=src --cov-report=term-missing --cov-fail-under=80
```

Frontend checks:

```powershell
cd src/web_app
npm run test
npm run build
npm run lint
```

The backend suite covers input validation, calculations, retrieval, provider errors, agent collaboration, partial failures, and citation integrity. Frontend tests cover sample presets, calculations, missing basis, date boundaries, and retained CSV parsing utilities. CSV controls are not exposed in the UI.

Model calls are mocked in tests: the checks do not spend API credits or validate live model quality. Production builds and lint checks do not replace browser interaction testing.

## Data handling

- Holdings, dashboard state, portfolio-related Q&A, counters, and explored concepts stay in React memory and clear on reload or New conversation.
- Switching between Portfolio and Q&A preserves current in-memory holdings.
- General Q&A messages are saved in browser local storage. New conversation clears them.
- Portfolio-aware questions send holdings and relevant conversation history to the backend and AI provider. Requests use `store=False` for generated responses; this is not a guarantee of zero provider retention.
- The reviewed inline explanation endpoint receives holdings but does not call the model.
- Do not enter account numbers or sensitive personal identifiers.

## Troubleshooting

- **Cannot reach the backend:** run Uvicorn on port 8000 and use the Vite development URL.
- **Authentication or quota error:** check the API key, configured model access, and provider quota. Never place the key in frontend code.
- **Unrealized gain/loss unavailable:** enter shares and cost basis per share for at least one holding.
- **Portfolio toggle missing:** complete at least one valid holding; invalid rows clear the attached snapshot until corrected.
- **AI explanation unavailable:** the portfolio dashboard and reviewed explanation button remain usable; retry generated Q&A after resolving provider access.

## Scope

This is a local educational application with provider quotes, six agent roles, and an AI-reviewed learning corpus. It does not include fund look-through analysis, broker integrations, or investment forecasting. The 20% concentration flag and sample allocations are illustrative, not suitability judgments.

Public deployment still requires authentication, request throttling, monitoring, a retention policy, and deployment hardening. No personalized buy/sell recommendations or tax liability calculations are provided.
