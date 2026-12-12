"""Bounded multi-intent LangGraph routing, specialist communication and attributed synthesis."""
import re
from typing import TypedDict
from langgraph.graph import StateGraph, START, END
from src.agents.base import AgentRequest, AgentResult
from src.agents.adapters import FinanceAgent, PortfolioAgent
from src.agents.goals import GoalPlanningAgent
from src.agents.market import MarketAnalysisAgent
from src.agents.news import NewsSynthesizerAgent
from src.agents.tax import TaxEducationAgent

AGENTS = {a.name: a for a in [FinanceAgent(), PortfolioAgent(), GoalPlanningAgent(),
                             MarketAnalysisAgent(), NewsSynthesizerAgent(), TaxEducationAgent()]}
NAMES = {"finance": "Finance Q&A", "portfolio": "Portfolio Analysis", "market": "Market Analysis",
         "goals": "Goal Planning", "news": "News Synthesizer", "tax": "Tax Education"}

class ConversationState(TypedDict, total=False):
    requested_agent: str
    request: AgentRequest
    intents: list[str]
    outputs: list[dict]
    cursor: int
    answer: str
    sources: list[dict]
    degraded: bool

def select_intents(question, requested="auto", context=None):
    context = context or {}
    if requested != "auto":
        if requested == "finance" and context.get("holdings"):
            return ["finance", "portfolio"]
        return [requested]
    text = question.lower()
    intents = []
    patterns = [
        ("tax", r"\b(tax|taxes|ira|roth|401k|401\(k\)|hsa|529|capital gains?)\b"),
        ("news", r"\b(news|headlines?|latest news)\b"),
        ("market", r"\b(current price|stock price|quote|market today|market overview|trading at)\b"),
        ("goals", r"\b(goal|goals|save for|saving for|down payment|how much.*save|retirement plan)\b"),
        ("portfolio", r"\b(my portfolio|my holdings|rebalance my|review my allocation)\b"),
    ]
    for agent, pattern in patterns:
        if re.search(pattern, text):
            intents.append(agent)
    if context.get("holdings") and "portfolio" not in intents:
        intents = ["finance", "portfolio", *intents]
    return list(dict.fromkeys(intents))[:3] or ["finance"]

def route(state):
    return {"intents": select_intents(state["request"].question, state["requested_agent"],
                                      state["request"].context), "outputs": [], "cursor": 0}

def specialist(state):
    intent = state["intents"][state["cursor"]]
    request = state["request"].model_copy(deep=True)
    educator = next((o for o in state["outputs"] if o["agent"] == "finance" and not o["degraded"]), None)
    if educator:
        request.context["finance_answer"] = educator["answer"]
    if intent == "goals" and "goal" not in request.context:
        result = AgentResult(agent=intent, answer="Open Goal Planning and enter a target, time horizon, starting balance, and monthly savings. Projections require explicit assumptions.")
    elif intent in {"market", "news"} and not request.context.get("symbol"):
        result = AgentResult(agent=intent, answer="Choose a ticker in Market Analysis or News Synthesizer, or supply a ticker with your question.")
    else:
        result = AGENTS[intent].run(request)
    return {"outputs": [*state["outputs"], result.model_dump()], "cursor": state["cursor"] + 1}

def combine(state):
    outputs = state["outputs"]
    sources, seen = [], set()
    for output in outputs:
        for source in output["sources"]:
            key = (source.get("url"), source.get("chunk_id"))
            if key not in seen:
                sources.append(source)
                seen.add(key)
    answer = "\n\n".join((NAMES[o["agent"]] + "\n" if len(outputs) > 1 else "") + o["answer"] for o in outputs)
    return {"answer": answer, "sources": sources, "degraded": any(o["degraded"] for o in outputs)}

builder = StateGraph(ConversationState)
builder.add_node("route", route)
builder.add_node("specialist", specialist)
builder.add_node("synthesize", combine)
builder.add_edge(START, "route")
builder.add_edge("route", "specialist")
builder.add_conditional_edges("specialist", lambda s: "next" if s["cursor"] < len(s["intents"]) else "done",
                              {"next": "specialist", "done": "synthesize"})
builder.add_edge("synthesize", END)
agent_workflow = builder.compile()
