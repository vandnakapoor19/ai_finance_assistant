"""HTTP boundary for specialist agents, local sessions, knowledge and market data."""
import re
from typing import Literal
from uuid import UUID
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel, ConfigDict, Field, field_validator
from src.agents.base import AgentName, AgentRequest
from src.agents.goals import GoalInput, project_goal
from src.agents.portfolio import Holding
from src.core.agent_workflow import agent_workflow
from src.core.knowledge import ARTICLES, GLOSSARY, get_index
from src.core.market_data import market_data, MarketUnavailable, validate_symbol
from src.core.sessions import sessions

router = APIRouter(prefix="/api")

class Turn(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=24000)

class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")
    question: str = Field(min_length=1, max_length=4000)
    agent: AgentName = "auto"
    history: list[Turn] = Field(default_factory=list, max_length=12)
    holdings: list[Holding] | None = Field(default=None, min_length=1, max_length=100)
    goal: GoalInput | None = None
    symbol: str | None = Field(default=None, max_length=20)
    session_id: UUID | None = None
    remember: bool = False

    @field_validator("symbol")
    @classmethod
    def check_symbol(cls, value):
        return validate_symbol(value) if value else value

def infer_symbol(question):
    explicit = re.search(r"\$([A-Za-z][A-Za-z0-9.:-]{0,19})\b", question)
    if explicit:
        return validate_symbol(explicit[1])
    excluded = {"I", "A", "AI", "ETF", "ETFS", "IRA", "IRS", "USD", "RAG", "QA", "CD", "API"}
    return next((s for s in re.findall(r"\b[A-Z][A-Z0-9.-]{0,9}\b", question) if s not in excluded), None)

@router.post("/chat")
def chat(request: ChatRequest):
    scope = request.agent
    remember = request.remember and request.session_id is not None and not request.holdings
    with sessions.lock(request.session_id or "stateless"):
        stored_history, previous = sessions.read(request.session_id, scope) if remember else ([], {})
        history = [m.model_dump() for m in request.history] or stored_history
        context = dict(previous)
        symbol = request.symbol or infer_symbol(request.question)
        if symbol:
            context["symbol"] = symbol
        if request.goal is not None:
            context["goal"] = request.goal.model_dump(mode="json")
        if request.holdings:
            # Share the latest snapshot only; it is never persisted by this endpoint.
            context["holdings"] = [h.model_dump(mode="json") for h in request.holdings]
        result = agent_workflow.invoke({"requested_agent": request.agent,
                                        "request": AgentRequest(question=request.question, history=history, context=context)})
        if remember:
            sessions.append(request.session_id, scope, request.question, result["answer"],
                            {k: v for k, v in context.items() if k in {"symbol", "goal"}})
        return {k: result[k] for k in ("answer", "sources", "degraded", "intents", "outputs")}

@router.delete("/sessions/{session_id}", status_code=204)
def delete_session(session_id: UUID):
    with sessions.lock(session_id):
        sessions.delete(session_id)

@router.post("/goals/project")
def goals(goal: GoalInput):
    return project_goal(goal)

@router.get("/knowledge")
def knowledge(category: str | None = None, q: str = Query(default="", max_length=300)):
    articles = [a for a in ARTICLES if (not category or a["category"] == category)
                and (not q or q.lower() in (a["title"] + " " + a["text"]).lower())]
    return {"articles": articles, "categories": sorted({a["category"] for a in ARTICLES}),
            "total": len(ARTICLES), "index": get_index().build()}

@router.get("/glossary")
def glossary(q: str = Query(default="", max_length=300)):
    return {"terms": [t for t in GLOSSARY if q.lower() in (t["term"] + " " + t["definition"]).lower()]}

@router.get("/market/overview")
def overview(symbols: str = Query(default="SPY,QQQ,DIA", max_length=100)):
    try:
        tickers = list(dict.fromkeys(validate_symbol(s) for s in symbols.split(",")))
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    if not 1 <= len(tickers) <= 5:
        raise HTTPException(422, "Choose one to five tickers.")
    quotes, failures = [], []
    for symbol in tickers:
        try:
            quotes.append(market_data.quote(symbol))
        except MarketUnavailable as error:
            failures.append({"symbol": symbol, "message": str(error)})
    return {"quotes": quotes, "failures": failures,
            "note": "ETF proxies, not index levels. Provider quotes may be delayed or end-of-day."}

@router.get("/market/{symbol}/history")
def history(symbol: str):
    try:
        return market_data.history(symbol)
    except ValueError as error:
        raise HTTPException(422, str(error)) from None
    except MarketUnavailable as error:
        raise HTTPException(503, str(error)) from None
