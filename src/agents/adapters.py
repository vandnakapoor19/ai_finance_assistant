"""Adapt the existing educator and portfolio calculation workflow to the shared protocol."""
from openai import OpenAIError, AuthenticationError, RateLimitError, APIConnectionError
import os
from src.agents.base import AgentRequest, AgentResult, BaseAgent
from src.agents.finance_qa import answer_finance_question
from src.core.knowledge import retrieve, sources_for

class FinanceAgent(BaseAgent):
    name = "finance"

    def run(self, request: AgentRequest) -> AgentResult:
        articles = retrieve(request.question)
        try:
            answer = answer_finance_question(request.question, request.history)
            degraded = False
        except (OpenAIError, ValueError) as error:
            if isinstance(error, AuthenticationError):
                reason = "AI authentication failed. Check the backend OpenAI API key."
            elif isinstance(error, RateLimitError):
                reason = ("The AI project's spending limit has been reached. Check the OpenAI project's billing and spending limit."
                          if getattr(error, 'code', None) == 'project_spend_limit_exceeded'
                          else "AI usage quota or rate limit reached. Check API billing and usage limits, or retry later.")
            elif isinstance(error, APIConnectionError):
                reason = "The backend could not connect to the AI provider. Check its network connection and retry."
            elif isinstance(error, ValueError) and not os.getenv("OPENAI_API_KEY", "").strip():
                reason = "AI generation is unavailable because the backend OpenAI API key is not configured."
            else:
                reason = "The AI provider could not produce an answer. Please retry."
            # A retrieval result is reference material, not a generated answer.
            # Show one short introduction instead of dumping entire lesson chunks.
            articles = articles[:1]
            if articles:
                article = articles[0]
                introduction = article['text'].split('How it works', 1)[0].strip()
                words = introduction.split()
                excerpt = ' '.join(words[:90]) + ('…' if len(words) > 90 else '')
                answer = (reason + "\n\nFrom the learning library — " + article['title'] + ":\n" + excerpt
                          + "\n\nReference: " + article['url'])
            else:
                answer = reason + "\n\nNo sufficiently relevant article was found. Try asking about a specific financial concept."
            degraded = True
        return AgentResult(agent=self.name, answer=answer, degraded=degraded, sources=sources_for(articles))

class PortfolioAgent(BaseAgent):
    name = "portfolio"

    def run(self, request: AgentRequest) -> AgentResult:
        from src.core.workflow import workflow
        from src.agents.portfolio import Holding
        holdings = request.context.get("holdings")
        if not holdings:
            return AgentResult(agent=self.name, answer="Add holdings in Portfolio Analysis and enable portfolio sharing to analyze them.")
        result = workflow.invoke({"agent": "portfolio", "question": request.question,
                                  "history": request.history,
                                  "holdings": [Holding.model_validate(h) for h in holdings],
                                  "finance_answer": request.context.get("finance_answer", "")})
        articles = retrieve("portfolio allocation diversification", category="portfolio")
        return AgentResult(agent=self.name, answer=result["answer"], data=result["analysis"],
                           degraded=result["degraded"], sources=sources_for(articles))
