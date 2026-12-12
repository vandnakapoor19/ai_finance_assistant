from src.agents.base import AgentRequest, AgentResult, BaseAgent
from src.core.market_data import market_data, MarketUnavailable

class NewsSynthesizerAgent(BaseAgent):
    name = "news"

    def run(self, request: AgentRequest) -> AgentResult:
        try:
            data = market_data.news(request.context.get("symbol", "SPY"))
            articles = data["articles"]
            # Extractive digest: preserve publisher attribution without an extra model call.
            answer = "\n\n".join(f"{a['title']} ({a['publisher']}, {a['published_at']})\n"
                                   f"{a['summary']}\n{a['url']}" for a in articles[:5])
            answer = ("Publisher summaries, not independently verified reporting.\n\n" + answer
                      if articles else "No news articles were returned for this ticker.")
            if data["stale"]:
                answer = "Stale cached news. " + (data["warning"] or "") + "\n\n" + answer
            return AgentResult(agent=self.name, answer=answer, data=data, degraded=data["stale"],
                               sources=[{"title": a["title"], "url": a["url"]} for a in articles[:5]])
        except MarketUnavailable as error:
            return AgentResult(agent=self.name, answer=str(error), degraded=True)
