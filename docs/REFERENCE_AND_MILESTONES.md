# Reference application and milestone implementation

Reference inspected November 9, 2026:
[vxkudire/AI-Finance-Assistant](https://github.com/vxkudire/AI-Finance-Assistant).
Its base-agent, router, state, retrieval, synthesis, market and UI files were inspected.
This app independently implements those patterns without vendoring reference source or assets.

| Reference pattern | Implementation here |
| --- | --- |
| Six specialist agents | Shared protocol in src/agents/base.py, existing-agent adapters, market/goals/news/tax agents |
| Multi-intent routing | src/core/agent_workflow.py; explicit selection or keyword routing; at most three specialists |
| Conversation memory | Optional local SQLite history; scoped by session and selected agent |
| Domain retrieval | Category filtering, chunk provenance and relevance scores in FAISS |
| Combined answer | Deterministic synthesis preserves attribution and calculated numbers |
| Market dashboard | React ETF proxy quotes and daily-close history |
| Goal planning | Decimal projections, required savings and inflation adjustment |

The reference uses Streamlit, Pinecone, yfinance/RSS, optional PostgreSQL and MCP.
This implementation retains React/FastAPI, FAISS, Alpha Vantage, SQLite and direct service calls.

## Research

[LangChain](https://docs.langchain.com/oss/python/langchain/overview) provides a higher-level
agent harness. [LangGraph](https://docs.langchain.com/oss/python/langgraph/persistence) provides
explicit workflow state and persistence abstractions. [CrewAI](https://docs.crewai.com/en/concepts/crews)
organizes role/task-based crews. LangGraph is retained to keep the existing workflow and its bounded
execution inspectable. The deterministic router avoids another paid model request; it has limited
natural-language understanding.

[Khan Academy Financial Literacy](https://www.khanacademy.org/college-careers-more/financial-literacy)
informed topic organization. [Investor.gov](https://www.investor.gov/introduction-investing/investing-basics/investment-products)
and [CFPB](https://www.consumerfinance.gov/consumer-tools/) supply reference reading.
[Betterment rebalancing methods](https://www.betterment.com/help/portfolio-rebalancing-methods)
informed allocation/rebalancing explanations.
[Wealthfront tax-loss harvesting documentation](https://support.wealthfront.com/hc/en-us/articles/209348486-Tax-Loss-Harvesting)
illustrates the need to distinguish concepts from individual tax outcomes.
These are design observations, not endorsements. This application does not trade or harvest losses.

## Milestone coverage

1. Research and architecture: this document, ARCHITECTURE.md and shared agent contracts.
2. Knowledge: 61 original beginner articles with explanations, illustrations and knowledge checks,
   11 categories, a linked 61-term glossary, 42 reference records, seven tested portfolio fixtures
   and five existing UI presets. See [knowledge acceptance](KNOWLEDGE_BASE_ACCEPTANCE.md) for
   development completion criteria and the explicit distinction between AI checks and human approval.
3. Core agents: Finance Q&A, deterministic portfolio calculations and Alpha Vantage Market Analysis.
4. Advanced agents: monthly goal projections; an extractive attributed publisher-news digest;
   tax/account education without rates or liability calculations.
5. Workflow: bounded multi-intent LangGraph routing, educator-to-portfolio context, attributed
   synthesis, partial degradation and optional conversation persistence.
6. RAG: overlapping chunks, normalized float32 FAISS inner-product retrieval, category/score filters,
   source URLs and chunk IDs; local document ingestion.
7. UI: enabled specialist panels, market and projection charts with data tables, searchable library,
   loading/error states and responsive layout.
8. Data: Alpha Vantage quote/history/news access; persistent 15-minute cache; 12-second timeout;
   five requests per rolling minute and configurable rolling-day budget. Quota messages cause
   cooldown; failures are not cached. Successful data up to seven days old can be served on failure
   with a stale label. Provider dates differ from fetch timestamps.

## Important implementation limits

Default FAISS embeddings are offline TF-IDF vectors, which are lexical. Optional sentence-transformer
embeddings provide semantic retrieval. Corpus fingerprints invalidate old indexes when content changes.
The strict index CLI fails on errors; app retrieval discloses a lexical fallback if FAISS cannot load.

Conversation persistence is opt-in, bounded to 60 turns per session, and uses the last six turns as
context. Expired rows are removed on store access after seven days. Requests with holdings do not
read or write persistent memory. New conversation deletes the prior API session.
Session IDs are capabilities for a local single-user app, not an authentication system.

ETF proxies are not index levels. Quotes may be delayed/end-of-day depending on the provider plan.
News summaries are publisher text, not independently verified reporting. Tax content does not establish
current rules. Projections assume fixed effective annual growth and month-end contributions; they
omit fees and taxes and do not forecast returns.

Offline tests mock providers. Live API integration, optional semantic-model inference and browser
interaction require separate verification. Authentication and user-bound storage remain deployment work.
