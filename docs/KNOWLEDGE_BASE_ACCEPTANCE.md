# Knowledge Base Development acceptance

Updated November 15, 2026.

The four development deliverables are implemented. The corpus consists of original,
compact beginner articles, with curated official reference reading. It is not a
collection of copied third-party articles, and reference publishers do not author
or endorse the local articles.

| Deliverable | Evidence | Acceptance criterion |
| --- | --- | --- |
| 50–100 financial education articles | `data/knowledge/articles.json`: 61 articles | Unique IDs and titles; at least 150 words each; concept explanation, worked or qualitative illustration, and answered knowledge check |
| Content organized by category | `data/knowledge/categories.json`: 11 categories | Every article occurs exactly once in the category catalog; category totals match corpus contents |
| Financial glossary | `data/knowledge/glossary.json`: 61 definitions | Unique terms, article links, matching categories, and reference IDs |
| Sample portfolios for testing | `data/sample_portfolios.json`: 7 synthetic fixtures | Holdings validate against the application schema; independently specified totals, allocations, lot counts, basis coverage, and gains match calculations |

## Content and references

Each article retains its original ID and creation date and includes an update date,
beginner level, learning objective, reference title, reference IDs, and check status.
The article body contains the complete teaching text used by both the library and
retrieval; examples and knowledge checks are not hidden in unused metadata.

`data/knowledge/sources.json` records 42 unique references from Investor.gov,
FINRA, CFPB, IRS, TreasuryDirect, FDIC, and the Bureau of Labor Statistics.
Some related lessons share a reference. Check records distinguish retrieved pages
from retrieved search-index content. FDIC's reference was visible in the search
index, but direct browser retrieval returned HTTP 403; it is not recorded as a
successful direct fetch. A reference being accessible does not prove every local
sentence or guarantee future link availability.

An AI editorial pass checked conceptual consistency, example arithmetic, and
reference relevance. Metadata explicitly says **not human-reviewed**. No human,
licensed professional, or publisher approval is claimed or required to identify
these development deliverables as implemented. Independent editorial approval
remains a separate release decision. Source checks are dated observations, not
continuous link monitoring.

Examples use hypothetical amounts rather than live prices or promised returns.
Tax articles explain U.S. concepts without specifying current contribution limits,
tax brackets, or calculating individual liability. Reference pages may contain
time-sensitive figures; their presence does not incorporate those figures into
the local teaching text. The original prose and illustrations avoid copying source
articles. Locally imported documents retain their separate draft review status.

## Categories

| Category | Articles |
| --- | ---: |
| Stocks | 6 |
| Bonds | 9 |
| ETFs and funds | 8 |
| Cash and deposits | 5 |
| Financial basics | 10 |
| Portfolio concepts | 10 |
| Goals | 3 |
| Retirement | 3 |
| Tax concepts | 3 |
| Markets and accounts | 2 |
| Alternatives | 2 |

ETFs and funds includes mutual funds because the lessons compare fund wrappers
and strategies. Stable category IDs preserve compatibility with existing filters.

## Portfolio scenarios

The fixtures cover balanced allocations, single-security concentration, cash-only
holdings, mixed known/unknown basis, repeated-symbol lots, crypto and precious
metals, and fractional quantities. Each includes expected results written
independently of the calculator. Unknown basis produces an unavailable gain;
known gains can be positive or offset to zero. None represents a recommended
allocation or a real customer account. The five existing UI presets remain separate.

## Verification

The November 15 update adds a general finance overview and glossary definition.
Finance fallback responses now provide one concise library introduction and an
actionable provider error instead of dumping full lesson chunks. Regression tests
cover both retrieval backends' lexical paths, source attribution, authentication,
spending limits, rate limits, and unavailable connections.

Verified on November 14, 2026: **93 backend tests passed**, **11 frontend tests
passed**, frontend production build and lint passed, and the strict FAISS/TF-IDF
index build completed with 60 chunks and no fallback warning. Windows sandbox
restrictions required running pytest and frontend build/test helpers outside the
sandbox. Live model output and browser interactions were not evaluated.

`tests/test_knowledge_content.py` checks content completeness, category membership,
glossary/article/reference consistency, eight realistic retrieval questions, and
all seven portfolio fixtures. These checks detect data regressions; word count and
passing tests alone do not certify financial accuracy.

Run the backend suite from the repository root:

```powershell
.venv\Scripts\python.exe -m pytest -q -p no:cacheprovider --basetemp .data/knowledge-check-temp
.venv\Scripts\python.exe -m src.core.knowledge --build
```

Use a fresh `--basetemp` directory if that path already contains results you need
to retain: pytest manages and may clear its specified temporary directory.
Rebuild the index and restart the backend after corpus edits. The corpus fingerprint
also invalidates older persisted indexes automatically. Offline verification uses
TF-IDF/FAISS and mocked external providers, not live model answer evaluation.
