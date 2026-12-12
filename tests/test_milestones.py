"""Offline acceptance tests for new milestones; no paid provider calls."""
from decimal import Decimal
import json
from uuid import uuid4
from unittest.mock import patch
import httpx
import pytest
from fastapi.testclient import TestClient
from src.agents.base import AgentRequest
from src.agents.goals import GoalInput, project_goal
from src.agents.market import MarketAnalysisAgent
from src.core.main import app
from src.core.agent_workflow import select_intents, agent_workflow
from src.core.knowledge import ARTICLES, GLOSSARY, KnowledgeIndex, chunk_articles
from src.core.market_data import MarketDataService, MarketUnavailable
from src.core.sessions import SessionStore

client = TestClient(app)

def quote_payload(price="100", day="2026-11-06"):
    return {"Global Quote": {"01. symbol": "SPY", "05. price": price,
            "07. latest trading day": day, "09. change": "1", "10. change percent": "1%"}}

def service(tmp_path, handler, clock):
    return MarketDataService(tmp_path / "market.db", httpx.Client(transport=httpx.MockTransport(handler)), clock=lambda: clock[0])

def test_zero_growth_goal_and_end_of_month_contributions():
    result = project_goal(GoalInput(initial=1000, monthly_contribution=100, target=3400, years=2))
    assert result["projected_value"] == 3400
    assert result["total_contributed"] == 3400
    assert result["required_monthly_contribution"] == 100
    assert result["target_reached_month"] == 24
    assert len(result["points"]) == 3

def test_projection_growth_inflation_and_negative_return():
    goal = GoalInput(initial=1000, monthly_contribution=0, years=1,
                     annual_return_percent=12, inflation_percent=2)
    result = project_goal(goal)
    assert result["projected_value"] == 1120
    assert result["purchasing_power_today"] == pytest.approx(1098.04)
    loss = project_goal(goal.model_copy(update={"annual_return_percent": Decimal("-10")}))
    assert loss["projected_value"] == 900

@pytest.mark.parametrize("input", [{"years": 0}, {"initial": -1}, {"annual_return_percent": "NaN"},
                                   {"inflation_percent": 21}, {"years": 1000}, {"target": 0}])
def test_projection_rejects_invalid_assumptions(input):
    assert client.post("/api/goals/project", json=input).status_code == 422

def test_goal_already_reached_and_rounding_up():
    result = project_goal(GoalInput(initial=20000, target=10000))
    assert result["target_reached_month"] == 0
    assert result["required_monthly_contribution"] == 0
    assert project_goal(GoalInput(target=1, years=1))["required_monthly_contribution"] == 0.09

def test_corpus_glossary_and_relevant_attributed_retrieval(tmp_path):
    assert 50 <= len(ARTICLES) <= 100
    assert len({a["id"] for a in ARTICLES}) == len(ARTICLES)
    assert len(GLOSSARY) >= 50
    index = KnowledgeIndex(directory=tmp_path)
    assert index.build(strict=True)["backend"] == "faiss-tfidf"
    results = index.search("how do bond prices change when interest rates rise", category="bonds")
    assert results and all(a["category"] == "bonds" for a in results)
    assert any("interest rates" in a["title"].lower() for a in results)
    assert all(a["chunk_id"] and a["url"].startswith("https://") and a["score"] > 0 for a in results)
    assert index.search("zxqvzzzyy") == []
    assert index.search("stocks", category="missing") == []

def test_index_persistence_and_corpus_invalidation(tmp_path):
    index = KnowledgeIndex(directory=tmp_path)
    first = index.build(strict=True)["fingerprint"]
    again = KnowledgeIndex(directory=tmp_path)
    assert again.build(strict=True)["fingerprint"] == first
    assert again.search("ETF")[0]["id"] == index.search("ETF")[0]["id"]
    modified = [{**a, "text": a["text"] + " Changed."} for a in ARTICLES]
    assert KnowledgeIndex(articles=modified, directory=tmp_path).build(strict=True)["fingerprint"] != first

def test_chunking_preserves_tail_and_source():
    article = {**ARTICLES[0], "text": " ".join(str(i) for i in range(401))}
    chunks = chunk_articles([article], chunk_words=100, overlap=20)
    assert chunks[-1]["text"].endswith("400")
    assert all(c["url"] == article["url"] for c in chunks)
    assert len({c["chunk_id"] for c in chunks}) == len(chunks)

def test_cache_avoids_duplicate_calls_and_uses_stale_on_failure(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    clock, calls = [10000], []
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json=quote_payload()) if len(calls) == 1 else httpx.Response(503)
    data = service(tmp_path, handler, clock)
    assert data.quote("spy")["cache_status"] == "fetched"
    assert data.quote("SPY")["cache_status"] == "cached"
    assert len(calls) == 1
    clock[0] += 901
    stale = data.quote("SPY")
    assert stale["stale"] and stale["warning"] and stale["data_as_of"] == "2026-11-06"
    clock[0] += 8 * 86400
    with pytest.raises(MarketUnavailable):
        data.quote("SPY")

def test_provider_rate_limit_cooldown_and_no_failure_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    calls, clock = [], [10000]
    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"Information": "Daily quota"})
    data = service(tmp_path, handler, clock)
    for _ in range(2):
        with pytest.raises(MarketUnavailable):
            data.quote("SPY")
    assert len(calls) == 1
    with data._db() as db:
        assert db.execute("SELECT COUNT(*) FROM cache").fetchone()[0] == 0

def test_persistent_daily_budget_across_instances(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    monkeypatch.setenv("ALPHA_VANTAGE_DAILY_BUDGET", "1")
    clock = [10000]
    data = service(tmp_path, lambda _: httpx.Response(200, json=quote_payload()), clock)
    data.quote("SPY")
    another = service(tmp_path, lambda _: pytest.fail("Budget should prevent a second call"), clock)
    with pytest.raises(MarketUnavailable):
        another.quote("QQQ")

@pytest.mark.parametrize("body", [{"Global Quote": {}}, quote_payload("NaN"), {"Error Message": "Invalid symbol"}, []])
def test_invalid_market_payload_degrades_without_inventing_prices(tmp_path, monkeypatch, body):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    data = service(tmp_path, lambda _: httpx.Response(200, json=body), [10000])
    with patch("src.agents.market.market_data", data):
        result = MarketAnalysisAgent().run(AgentRequest(question="Price?", context={"symbol": "SPY"}))
    assert result.degraded and not result.data

def test_market_overview_preserves_partial_success():
    def get_quote(symbol):
        if symbol == "QQQ":
            raise MarketUnavailable("Unavailable")
        return {"symbol": symbol, "price": 100}
    with patch("src.core.features_api.market_data.quote", side_effect=get_quote):
        response = client.get("/api/market/overview?symbols=SPY,QQQ")
    assert response.status_code == 200
    assert response.json()["quotes"][0]["symbol"] == "SPY"
    assert response.json()["failures"][0]["symbol"] == "QQQ"
    assert client.get("/api/market/overview?symbols=bad%20symbol").status_code == 422

def test_routing_multiple_intents_and_explicit_selection():
    assert select_intents("Explain capital gains tax and current price for AAPL") == ["tax", "market"]
    assert select_intents("Explain diversification") == ["finance"]
    assert select_intents("tax", requested="market") == ["market"]
    assert select_intents("Explain allocation", context={"holdings": [{}]}) == ["finance", "portfolio"]

def test_collaboration_preserves_portfolio_when_model_unavailable():
    with patch("src.agents.adapters.answer_finance_question", side_effect=ValueError("missing key")), \
         patch("src.core.workflow.generate_answer", side_effect=ValueError("missing key")):
        result = agent_workflow.invoke({"requested_agent": "auto", "request": AgentRequest(
            question="Explain diversification", context={"holdings": [{"symbol": "AAA", "value": 100, "asset_class": "Stocks"}]})})
    assert result["degraded"]
    assert result["intents"] == ["finance", "portfolio"]
    assert result["outputs"][1]["data"]["total_value"] == 100
    assert "Finance Q&A" in result["answer"] and "Portfolio Analysis" in result["answer"]

def test_session_memory_is_scoped_bounded_and_deletable(tmp_path):
    store = SessionStore(tmp_path / "sessions.db")
    a, b = str(uuid4()), str(uuid4())
    for i in range(70):
        store.append(a, "finance", str(i), "Answer", {"symbol": "SPY"})
    history, context = store.read(a, "finance")
    assert len(history) == 12 and history[-2]["content"] == "69"
    assert context["symbol"] == "SPY"
    assert store.read(a, "tax") == ([], {})
    assert store.read(b, "finance") == ([], {})
    with store._db() as db:
        assert db.execute("SELECT COUNT(*) FROM turns").fetchone()[0] == 60
    store.delete(a)
    assert store.read(a, "finance") == ([], {})

def test_chat_restores_context_and_does_not_persist_shared_holdings(tmp_path):
    store = SessionStore(tmp_path / "session.db")
    session = str(uuid4())
    with patch("src.core.features_api.sessions", store):
        first = client.post("/api/chat", json={"agent": "goals", "question": "Project this", "session_id": session,
                                               "remember": True, "goal": {"target": 9000, "years": 3}})
        second = client.post("/api/chat", json={"agent": "goals", "question": "What were my assumptions?",
                                                "session_id": session, "remember": True})
        assert first.status_code == second.status_code == 200
        assert second.json()["outputs"][0]["data"]["target"] == 9000
        with patch("src.agents.adapters.answer_finance_question", side_effect=ValueError("missing")), \
             patch("src.core.workflow.generate_answer", side_effect=ValueError("missing")):
            client.post("/api/chat", json={"agent": "finance", "question": "Explain", "session_id": session,
                                          "remember": True, "holdings": [{"symbol": "AAA", "value": 100, "asset_class": "Stocks"}]})
        assert store.read(session, "finance") == ([], {})
        assert client.delete("/api/sessions/" + session).status_code == 204
        assert store.read(session, "goals") == ([], {})

def test_news_and_tax_are_available_offline_with_attribution():
    with patch("src.agents.news.market_data.news", return_value={
        "articles": [{"title": "Sample", "publisher": "Publisher", "published_at": "20261109",
                      "summary": "Example publisher summary.", "url": "https://example.com/news"}], "stale": False}):
        response = client.post("/api/chat", json={"agent": "news", "symbol": "SPY", "question": "Headlines?"})
    assert response.status_code == 200
    assert response.json()["sources"][0]["url"] == "https://example.com/news"
    tax = client.post("/api/chat", json={"agent": "tax", "question": "What is cost basis?"})
    assert tax.status_code == 200 and tax.json()["sources"]
    assert "current rates" in tax.json()["answer"]

def test_api_knowledge_and_request_validation():
    response = client.get("/api/knowledge?category=stocks&q=dividends").json()
    assert response["total"] == len(ARTICLES)
    assert all(a["category"] == "stocks" for a in response["articles"])
    assert client.get("/api/glossary?q=bond").json()["terms"]
    assert client.post("/api/chat", json={"question": "   "}).status_code == 422
    assert client.post("/api/chat", json={"question": "test", "agent": "unknown"}).status_code == 422
    assert client.post("/api/chat", json={"question": "test", "session_id": "guess"}).status_code == 422


def test_document_ingestion_validates_batch_and_updates_existing_file(tmp_path):
    from src.core.ingest import ingest
    documents = tmp_path / "input"
    documents.mkdir()
    source = documents / "bond.md"
    source.write_text("# Bonds\nSource: https://example.org/bonds\nCategory: bonds\n\n" +
                      "An educational explanation of issuer payments and investment risks. " * 8, encoding="utf-8")
    output = tmp_path / "articles.json"
    assert ingest(documents, output) == 1
    original = json.loads(output.read_text())
    source.write_text(source.read_text() + "\nAdditional information.", encoding="utf-8")
    assert ingest(documents, output) == 1
    updated = json.loads(output.read_text())
    assert len(updated) == 1 and updated[0]["id"] == original[0]["id"]
    assert updated[0]["text"].endswith("Additional information.")
    (documents / "invalid.md").write_text("# Missing metadata", encoding="utf-8")
    with pytest.raises(ValueError):
        ingest(documents, output)
    assert json.loads(output.read_text()) == updated

def test_invalid_history_is_not_cached_and_http_rate_limit_is_bounded(tmp_path, monkeypatch):
    monkeypatch.setenv("ALPHA_VANTAGE_API_KEY", "test-key")
    data = service(tmp_path, lambda _: httpx.Response(200, json={
        "Time Series (Daily)": {"2026-11-09": {"4. close": "NaN"}}}), [10000])
    with pytest.raises(MarketUnavailable):
        data.history("SPY")
    with data._db() as db:
        assert db.execute("SELECT COUNT(*) FROM cache").fetchone()[0] == 0
    limited = service(tmp_path, lambda _: httpx.Response(429), [11000])
    with pytest.raises(MarketUnavailable, match="rate limit"):
        limited.quote("SPY")

def test_lexical_fallback_is_disclosed_and_retrieval_still_works(tmp_path):
    import sys
    with patch.dict(sys.modules, {"faiss": None}):
        index = KnowledgeIndex(directory=tmp_path)
        assert index.search("diversification")
        assert index.status["backend"] == "lexical-fallback"
        with pytest.raises(RuntimeError):
            index.build(strict=True)

def test_expired_session_history_is_removed_on_access(tmp_path):
    store = SessionStore(tmp_path / "expired.db")
    key = str(uuid4())
    store.append(key, "finance", "Old question", "Old answer", {})
    with store._db() as db:
        db.execute("UPDATE turns SET created=0")
    assert store.read(key, "finance") == ([], {})
